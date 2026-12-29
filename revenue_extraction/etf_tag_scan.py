"""Run from revenue_extraction. Offline, no benchmark or model inputs."""
from report_period import ACTIVE as PERIOD_SPEC
from pipeline_paths import RESULTS, DART_ARCHIVE
import csv, json, re, sys, os, hashlib
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
ROOT=DART_ARCHIVE
ETF=ROOT/'ETF_202609.csv'
INDEX=ROOT/'xml_index.csv'
OUT=(RESULTS / 'etf765_tags_202609').resolve()
def guard(event,args):
    if event.startswith('socket.'):raise PermissionError(event)
    if event!='open' or not isinstance(args[0],str):return
    p=Path(os.path.abspath(args[0]))
    if p in (ETF,INDEX) or p.is_relative_to(OUT):return
    if p.is_relative_to(ROOT/'main') and p.suffix=='.xml':return
    if p.is_relative_to(OUT.parent) or p.suffix.lower() in {'.json','.jsonl','.xml','.csv','.xls','.xlsx','.db','.sqlite','.tsv','.env','.xbrl','.parquet'}:raise PermissionError(p)
sys.addaudithook(guard)
from stage1_axes import parse, SEG, SC, CON, PROD, CODES
from table_search50 import Table,clean,flat,SCALES,reporting_unit,currency_of
from extract_selected import Grid
from verify_selected import pos,won
TABLES=re.compile(r'<TABLE(?=[\s>])[^>]*>.*?</TABLE>',re.S)
PERIOD=PERIOD_SPEC.context
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def jobs():
    index={r['경로'].replace(chr(92),'/'):r for r in read(INDEX) if r['구분']=='본문' and r['결산기']=='2026.09'}
    jobs=[]
    for r in read(ETF):
        c,n=r['종목코드'],r['접수번호']
        a=dict(stock=c,name=r['회사'],receipt=n,kind=r['종류'],facts=[],errors=[])
        if n:
            path=f'main/{c}/{n}.xml'
            assert r['경로'].replace(chr(92),'/')==path and path in index
            a['index_sha']=index[path]['SHA256']
        jobs.append(a)
    assert len({a['stock'] for a in jobs})==len(jobs)==765
    return jobs

def scan(a):
    if a['kind']!=PERIOD_SPEC.kind:return a
    b=(ROOT/'main'/a['stock']/(a['receipt']+'.xml')).read_bytes()
    a['sha']=sha(b)
    s=b.decode('utf-8-sig')
    if a['sha']!=a['index_sha']:
        normalized=b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n',3)
        if sha(normalized)!=a['index_sha']:raise ValueError(a['stock'])
        a['newline_only']=True
    sections=[(m.start(),m[1]) for m in re.finditer(r'AASSOCNOTE="D-0-3-(\d+)-0"',s)]
    a['sections']=sorted(set(sec for _,sec in sections))
    for i,m in enumerate(TABLES.finditer(s),1):
        raw=m[0]
        sec=next((sec for off,sec in reversed(sections) if off<=m.start()),'')
        financial_statement=a.get('finance') and re.search(
            r'ACODE="ifrs-full_(?:InterestRevenueExpense|FeeAndCommissionIncomeExpense|InsuranceServiceResult|ProfitLossFromOperatingActivities)"',raw)
        stmt=sec in ('2','4') and (bool(financial_statement) or ('누적' in raw and '3개월' in raw) or
            (PERIOD_SPEC.kind == '사업' and 'ACODE="ifrs-full_Revenue"' in raw and '매출원가' in raw))
        if PERIOD not in raw or (not stmt and not re.search(r'ACODE="[^"]*(?:Revenue|Turnover|Sales|OperatingIncome)',raw,re.I)):continue
        pre=clean(s[max(0,m.start()-1400):m.start()])[-330:]
        t=Table(i,raw,'',pre,'')
        t.unit=reporting_unit(t)
        if not t.grid:continue
        grid=Grid(t)
        for k,meta in t.meta.items():
            ctx=meta.get('ACONTEXT','')
            if not ctx.startswith(PERIOD+'_'):continue
            code=meta.get('ACODE','')
            y,x=pos(k)
            if not (stmt and y<=9) and not re.search('Revenue|Turnover|Sales|OperatingIncome',code,re.I):continue
            try:_,pairs=parse(ctx)
            except ValueError:
                a['errors'].append(t.id+':'+k+' context')
                continue
            scopes=[v for _,ax,_,v in pairs if ax==CON]
            scope={('ConsolidatedMember',):'연결',('SeparateMember',):'별도'}.get(tuple(scopes),'')
            dims={ax:v for _,ax,_,v in pairs if ax!=CON}
            if len(dims)+len(scopes)!=len(pairs):continue
            if not stmt and dims and not (set(dims)&{SEG,PROD,SC,'PerformanceObligationsAxis','ContinuingAndDiscontinuedOperationsAxis'} or any(re.search('Segment|Product|Service|Division|Business',ax) for ax in dims)):continue
            if stmt and dims:continue
            try:v=won(t,k,t.unit)
            except (ValueError,ArithmeticError,KeyError):v=None
            paths=[[(j,t.cells[j]) for j in path if len(t.cells[j])<140] for path in (grid.left(y,x),grid.path(grid.at(z,x) for z in range(1,y)))]
            a['facts'].append(dict(table=t.id,cell=k,scope=scope,sec=sec,stmt=stmt,unit=t.unit,scale=SCALES.get(t.unit),dec=meta.get('ADECIMAL'),neg=meta.get('ANEGATED',''),code=code,ctx=ctx,dims=dims,won=v,raw=t.cells[k][:80],paths=paths,pre=pre[-125:],head=t.text[:125]))
    return a

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    work=jobs()
    cfg=dict(period=PERIOD,source='DART main XML',universe=sha(ETF.read_bytes()),index=sha(INDEX.read_bytes()),code=sha(Path(__file__).read_bytes()),retries=0,rule='half unit per displayed cell, no imputation',jobs=work)
    (OUT/'settings.json').write_text(json.dumps(cfg,ensure_ascii=False),encoding='utf8')
    with ProcessPoolExecutor(8) as pool,(OUT/'facts.jsonl').open('w',encoding='utf8') as fp:
        for i,r in enumerate(pool.map(scan,work),1):
            fp.write(json.dumps(r,ensure_ascii=False)+'\n')
            if i%100==0:print(i,flush=True)
    print(sha((OUT/'facts.jsonl').read_bytes()))
