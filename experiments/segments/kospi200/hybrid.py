"""Sequential Agent 2 with a local MCP client. No paid calls without --live."""
import argparse
import asyncio
import csv
import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from typing import Callable, Literal, TypedDict

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import dotenv_values
from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from langgraph.graph import START, END, StateGraph

from dart_mcp import DEFAULT_DB, ROOT, c, connect
from classify_only import prompt

HERE=Path(__file__).resolve().parent
REQUIRED=('get_products','get_business_overview')
OPTIONAL=('get_segment_details','get_sales_info')
DEST=ROOT/'hybrid'
INSTRUCTIONS=prompt+"""
처음에는 제품표와 사업 개요만 있다. 추가 정보가 필요할 때 available_tools 중 하나를 action으로 고르고 segments=[]로 반환한다.
제품의 산업별 용도나 공급망을 확인하려면 get_segment_details, 판매 또는 납품 근거가 필요하면 get_sales_info를 선택한다.
근거가 충분하면 즉시 finish로 전체 부문을 분류한다. 조회한 자료에서 확인되지 않는 내용은 추정하지 않는다.
조회할 도구가 없으면 finish를 선택하고 근거가 부족한 부문은 matches=[]로 둔다.
"""


class Decision(c.Strict):
    action: Literal['finish','get_segment_details','get_sales_info']
    segments: list[c.Assignment]


def cohort(path: Path, code: str | None) -> list[dict]:
    with closing(connect(path)) as db:
        data=[]
        for row in db.execute("""SELECT * FROM filings WHERE status='EXTRACTED'
                    AND period='2026Q3' AND (? IS NULL OR code=?) ORDER BY rowid""",(code,code)):
            parts=db.execute("""SELECT cell_id,segment FROM segment_revenues WHERE receipt=?
                AND amount_krw IS NOT NULL AND status IN ('XBRL_MATCH','XML_ONLY','SINGLE_SEGMENT')
                ORDER BY rowid""",(row['receipt'],)).fetchall()
            if parts:
                data.append(dict(row,segments=[dict(p) for p in parts]))
        if not data:
            raise ValueError('검증된 매출 부문 없음')
        return data


async def fetch(session: ClientSession, name: str, receipt: str) -> dict:
    result=await session.call_tool(name,{'receipt':receipt})
    if result.isError or not isinstance(result.structuredContent,dict):
        raise ValueError(f'{receipt} MCP 조회 실패 {name}')
    return result.structuredContent


def validate(result: Decision, data: dict, sources: dict) -> list[dict]:
    if result.action!='finish' or sorted(x.cell_id for x in result.segments)!=sorted(s['cell_id'] for s in data['segments']):
        raise ValueError('부문 ID 누락 또는 중복')
    saved=[]
    for part in result.segments:
        themes={m.theme for m in part.matches}
        if len(themes)!=len(part.matches) or not themes.issubset(data['themes']) or ('기타' in themes and len(themes)>1):
            raise ValueError('테마 목록 또는 중복 오류')
        if not part.matches:
            saved.append(dict(cell_id=part.cell_id,theme='',relation='',evidence='',reason='근거 부족',source=''))
        for m in part.matches:
            quote=c.compact(m.evidence)
            origin=next((name for name,blocks in sources.items() if any(quote in c.compact(b) for b in blocks)),None)
            if not origin or len(quote)<2 or not m.reason.strip():
                raise ValueError('조회한 자료에 없는 근거')
            saved.append(dict(cell_id=part.cell_id,source=origin,**m.model_dump()))
    return saved


class State(TypedDict, total=False):
    data: dict
    sources: dict[str,list[str]]
    decision: Decision
    records: list[dict]
    retries: int
    retry: bool


async def classify(session: ClientSession, firm: dict, decide: Callable[[dict],Decision] | None,
                   audit: bool=False) -> tuple[list[dict],list[str]]:
    graph=StateGraph(State)

    def reader(tool: str) -> Callable:
        async def read(state: State) -> State:
            section=await fetch(session,tool,firm['receipt'])
            blocks=[s for value in section.values() for s in (value if isinstance(value,list) else [value]) if s]
            if tool in REQUIRED and not blocks:
                raise ValueError('필수 입력 누락')
            return State(data={**state['data'],**section}, sources={**state['sources'],tool:blocks})
        return read

    def infer(state: State) -> State:
        allowed=[name for name in OPTIONAL if name not in state['sources']]
        if decide is None:
            raise RuntimeError('모델 미설정')
        return State(decision=decide(dict(state['data'],available_tools=allowed)))

    def route(state: State) -> str:
        d=state['decision']
        if d.action in OPTIONAL and d.action not in state['sources'] and not d.segments:
            return d.action
        return 'verify'

    def verify(state: State) -> State:
        try:
            records=validate(state['decision'],state['data'],state['sources'])
            return State(records=records,retry=False)
        except ValueError as exc:
            if state['retries']>=1:
                raise
            return State(retry=True,retries=1,data=dict(state['data'],validation_error=str(exc)))

    if decide is None:
        previous=START
        for tool in REQUIRED+(OPTIONAL if audit else ()):
            graph.add_node(tool,reader(tool))
            graph.add_edge(previous,tool)
            previous=tool
        graph.add_edge(previous,END)
    else:
        for tool in REQUIRED+OPTIONAL:
            graph.add_node(tool,reader(tool))
        graph.add_node('decide',infer)
        graph.add_node('verify',verify)
        graph.add_edge(START,REQUIRED[0])
        graph.add_edge(REQUIRED[0],REQUIRED[1])
        for tool in (REQUIRED[1],*OPTIONAL):
            graph.add_edge(tool,'decide')
        graph.add_conditional_edges('decide',route,[*OPTIONAL,'verify'])
        graph.add_conditional_edges('verify',lambda s:'decide' if s['retry'] else END,['decide',END])
    data=dict(company=firm['company'],segments=firm['segments'],themes=c.read_json('themes.json'))
    final=await graph.compile().ainvoke(State(data=data,sources={},retries=0,records=[]))
    return final['records'],list(final['sources'])


def agent(model: str,key: str) -> Callable[[dict],Decision]:
    llm=init_chat_model(model,model_provider='openai',api_key=key,timeout=100,
                        max_retries=1,use_responses_api=True,store=False)
    template=ChatPromptTemplate.from_messages([('system',INSTRUCTIONS),('human','{filing}')])
    chain=template | llm.with_structured_output(Decision,method='json_schema',strict=True,include_raw=True)
    def decide(data: dict) -> Decision:
        response=chain.invoke({'filing':json.dumps(data,ensure_ascii=False)})
        raw=response['raw']
        if raw.usage_metadata:
            c.out.mkdir(parents=True,exist_ok=True)
            with (c.out/'api_usage.jsonl').open('a',encoding='utf8') as log:
                print(json.dumps(dict(stage='hybrid_theme',model=model,response_id=raw.id,
                                      usage=raw.usage_metadata)),file=log)
        if response['parsed'] is None:
            raise ValueError('모델 응답 미확정')
        return Decision.model_validate(response['parsed'])
    return decide


def initialize(db: sqlite3.Connection) -> None:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS runs(
      receipt TEXT PRIMARY KEY,code TEXT,company TEXT,signature TEXT,model TEXT,tools TEXT);
    CREATE TABLE IF NOT EXISTS matches(
      receipt TEXT REFERENCES runs(receipt),cell_id TEXT,segment TEXT,theme TEXT,relation TEXT,
      evidence TEXT,reason TEXT,source TEXT,PRIMARY KEY(receipt,cell_id,theme));
    """)


async def process(session: ClientSession, firms: list[dict], db: sqlite3.Connection,
                  decide: Callable[[dict],Decision], model: str, limit: int | None=None) -> None:
    initialize(db)
    completed=0
    version=hashlib.sha256((INSTRUCTIONS+json.dumps(c.read_json('themes.json'))).encode())
    for fn in ['dart_mcp.py','classify_only.py','hybrid.py']:
        version.update((HERE/fn).read_bytes())
    for f in firms:
        n=f['receipt']
        sig=hashlib.sha256((version.hexdigest()+model+json.dumps(f,sort_keys=True)).encode()).hexdigest()
        if db.execute('SELECT 1 FROM runs WHERE receipt=? AND signature=?',(n,sig)).fetchone():
            print(n,'hybrid resume skip',f['company'])
            continue
        records,tools=await classify(session,f,decide)
        names={s['cell_id']:s['segment'] for s in f['segments']}
        with db:
            db.execute('DELETE FROM matches WHERE receipt=?',(n,))
            db.execute('INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?)',
                       (n,f['code'],f['company'],sig,model,','.join(tools)))
            db.executemany('INSERT INTO matches VALUES (?,?,?,?,?,?,?,?)',
                [(n,r['cell_id'],names[r['cell_id']],r['theme'],r['relation'],r['evidence'],r['reason'],r['source']) for r in records])
        print(n,'hybrid saved',f['company'],tools,flush=True)
        completed+=1
        if limit is not None and completed>=limit:
            break


def export(db: sqlite3.Connection, folder: Path) -> None:
    cur=db.execute("""SELECT code,company,segment,theme,relation,evidence,reason,source,cell_id,tools,model
        FROM runs JOIN matches USING(receipt) ORDER BY runs.rowid,matches.rowid""")
    with (folder/'themes.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        w=csv.writer(stream)
        w.writerow([col[0] for col in cur.description])
        w.writerows(cur)


async def run(args: argparse.Namespace) -> list[dict]:
    path=args.db.resolve()
    firms=cohort(path,args.code)
    if args.limit and not args.live:
        firms=firms[:args.limit]
    params=StdioServerParameters(command=sys.executable,args=['-X','utf8',str(HERE/'dart_mcp.py'),'--db',str(path)])
    async with stdio_client(params) as (reader,writer), ClientSession(reader,writer) as session:
        await session.initialize()
        names={tool.name for tool in (await session.list_tools()).tools}
        if names!=set(REQUIRED+OPTIONAL):
            raise ValueError('MCP 도구 구성 오류')
        if not args.live:
            previews=[]
            for f in firms:
                _,tools=await classify(session,f,None,args.audit)
                print(f['receipt'],'hybrid offline',f['company'],len(f['segments']),tools)
                previews.append(dict(code=f['code'],company=f['company'],segments=f['segments'],tools=tools))
            return previews
        env=dotenv_values(c.BASE.parents[1]/'.env')
        key,model=env.get('OPENAI_API_KEY'),env.get('THEME_MODEL')
        if not key or not model:
            raise ValueError('OPENAI_API_KEY / THEME_MODEL 설정 필요')
        DEST.mkdir(parents=True,exist_ok=True)
        if path==(DEST/'themes.sqlite').resolve():
            raise ValueError('입력 DB와 출력 DB가 동일합니다')
        with closing(sqlite3.connect(DEST/'themes.sqlite')) as db:
            initialize(db)
            try:
                await process(session,firms,db,agent(model,key),model,args.limit)
            finally:
                export(db,DEST)
            db.row_factory=sqlite3.Row
            return [dict(r) for f in firms for r in db.execute(
                'SELECT * FROM runs JOIN matches USING(receipt) WHERE receipt=?',(f['receipt'],))]


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument('--live',action='store_true',help='유료 모델 호출')
    mode.add_argument('--audit',action='store_true',help='모델 없이 네 도구 연결 확인')
    cli.add_argument('--db',type=Path,default=DEFAULT_DB)
    cli.add_argument('--code',help='종목코드 한 개')
    cli.add_argument('--limit',type=int)
    args=cli.parse_args()
    if args.limit is not None and args.limit<1:
        cli.error('limit must be positive')
    asyncio.run(run(args))
