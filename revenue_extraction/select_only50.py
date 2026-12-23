"""Replay unchanged Agent 1 candidate snapshots. Never send prior selections."""
from pipeline_paths import PROJECT_ROOT, RESULTS
from table_duo50 import LOG, save, dumps, common, run as explore_only
from pathlib import Path
from pydantic import BaseModel, ConfigDict
from openai import OpenAI
from dotenv import dotenv_values
from concurrent.futures import ThreadPoolExecutor
import csv,json,time

OUT=(RESULTS / 'table_python50')
class TableSelection(BaseModel):
    model_config=ConfigDict(extra='forbid')
    table_id:str
    reason:str

prompt=common+"""
후보 pages 중 가장 적합한 표 하나의 ID와 한국어 선택 근거 한 문장만 반환한다. 원문 자체를 비교하고 탐색 메모는 참고만 한다.
최우선은 당기 연결 전체 사업부문을 빠짐없이 포함한 부문별 외부매출 또는 조정후 매출. 미배분·연결조정이 있는 완전한 연결 영업부문 주석도 좋다. 일부 업종이나 일부 자회사만 있는 표, 고객별·지역별 표, 전기 표, 합계만 있는 표는 피한다. 동등하면 단위와 기간이 명확하고 추출이 쉬운 표를 선택. 단일부문 주석에도 사업의 개요 등 사업부별 표를 반드시 검토하고 사업부 표가 없으면 제품·서비스별 매출 허용. 내부/외부 불명도 제출. 적절한 매출표가 전혀 없으면 NONE. 구체적인 셀 좌표나 금액을 출력하지 마라."""
def read(p):return json.loads(p.read_text(encoding='utf8'))
def candidates(filename):
    local=OUT/'memory'/filename
    return local if local.exists() else LOG/filename
def select(item):
    c,name,n=item
    path=OUT/'choices'/(c+'.json')
    if path.exists():return
    source=candidates(path.name)
    if not source.exists() or 'selection_input' not in read(source):
        (OUT/'memory').mkdir(exist_ok=True)
        explore_only(item,explore_dir=OUT/'memory',api=client,model_name=model)
    snapshot=read(candidates(path.name))
    from table_search50 import Filing
    assert snapshot['sha']==Filing(c,n).sha
    payload=snapshot['selection_input']
    assert payload['company']==name
    fmt=TableSelection.model_json_schema()
    fmt['properties']['table_id']['enum']=[*payload['pages'],'NONE']
    result=dict(code=c,company=name,receipt=n,sha=snapshot['sha'],model=model,pending=True)
    save(path,result)
    try:
        res=client.responses.create(model=model,store=False,reasoning={'effort':'low'},instructions=prompt,input=dumps(payload),
           text={'format':dict(type='json_schema',name='selection',schema=fmt)})
        result['usage']=res.usage.model_dump()
        choice=TableSelection.model_validate_json(res.output_text)
        assert choice.table_id in fmt['properties']['table_id']['enum']
        result.update(choice.model_dump())
    except Exception as exc:
        result['error']=type(exc).__name__
        if hasattr(exc,'status_code'):result['status_code']=exc.status_code
    result['pending']=False
    save(path,result)
    print(name,result.get('table_id',result.get('error')),flush=True)

if __name__=='__main__':
    (OUT/'choices').mkdir(exist_ok=True,parents=True)
    env=dotenv_values(PROJECT_ROOT / '.env')
    model=env['THEME_MODEL']
    client=OpenAI(api_key=env['OPENAI_API_KEY'],timeout=100,max_retries=0)
    items=list(csv.reader((RESULTS / 'table_sample50.csv').read_text(encoding='utf-8-sig').splitlines()))
    assert len(items)==len(set(i[0] for i in items))==50
    start=time.monotonic()
    with ThreadPoolExecutor(8) as pool:list(pool.map(select,items))
    print(round(time.monotonic()-start))
