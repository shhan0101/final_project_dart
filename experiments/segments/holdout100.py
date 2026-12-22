"""Frozen random holdout from ETF issuers with a Q3 XML. No answer data."""
from pipeline_paths import DART_ARCHIVE
import csv,random,time,hashlib
from pathlib import Path
import select_only50 as s
from extract_selected import extract_choice
from verify_selected import checked_output
from period_gate import gate,half_years
from table_search50 import Filing
from concurrent.futures import ThreadPoolExecutor

OUT=Path('results/holdout100')
SEED=20261215
def rows(path):
    with open(path,encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def sample():
    old={r[0] for r in csv.reader(Path('results/table_sample50.csv').read_text(encoding='utf-8-sig').splitlines())}
    codes={r['company_code'] for r in rows('results/etf_theme_scope_2026Q3.csv')}-old
    pool={}
    for r in rows(DART_ARCHIVE / 'xml_index.csv'):
        c=r['종목코드']
        if c in codes and (r['구분'],r['결산기'],r['종류'])==('본문','2026.09','분기'):
            pool[c]=max(pool.get(c,('','','')),(c,r['회사'],r['접수번호']),key=lambda x:x[2])
    batch=random.Random(SEED).sample(sorted(pool.values()),100)
    print('pool',len(pool),'seed',SEED,flush=True)
    assert not old.intersection(x[0] for x in batch)
    return batch
def one(item):
    c,name,n=item
    path=OUT/(c+'.json')
    if path.exists():return
    a=dict(code=c,company=name,receipt=n,table_id='NONE',reason='',error='',extracted=[],scope='불명',period='불명',basis='',layout='')
    stage='XML'
    try:
        f=Filing(c,n)
        a['sha']=f.sha
        stage='탐색'
        s.select(item)
        choice=s.read(OUT/'choices'/path.name)
        stage='선택'
        if choice['pending'] or choice.get('error'):raise RuntimeError(choice.get('error','pending'))
        a.update(choice)
        a['selected_id']=choice['table_id']
        ids=s.read(s.candidates(path.name))['selection_input']['pages']
        stage='표 미선택' if choice['table_id']=='NONE' else '파싱'
        a.update(extract_choice(f,choice['table_id'],ids))
        for r in a['extracted']:r['section']=f.sections[f.tables[r['table']].section][0]
        a.update(checked_output(f.tables[a['table_id']],a['extracted']))
        stage=a['next_state']
    except Exception as exc:
        a.update(next_state='직접 검토',verified_cells=[])
        a['error']=type(exc).__name__+' '+str(exc)[:130]
        print(c,name,stage,a['error'],flush=True)
    if stage in ('파싱','검산 통과','직접 검토','표 미선택'):
        audit=a.get('verification',dict(state='추출 없음',flags=[],cells=[]))
        try:
            result=gate(f,dict(audit,code=c,receipt=n,table=a['table_id']),[a['selected_id'],*ids],prior)
            a['period_check']=result
            a['verified_cells']=result['rows'] if not audit['flags'] else []
            stage=a['next_state']='누적 확인' if a['verified_cells'] else '직접 검토'
        except (KeyError,ValueError,ArithmeticError,IndexError,StopIteration) as exc:
            stage='직접 검토'
            a.update(next_state=stage,verified_cells=[],period_error=str(exc))
    a['stage']=stage
    s.save(path,a)
if __name__=='__main__':
    prior=half_years()
    s.OUT=OUT
    s.LOG=OUT/'memory'
    for d in ('choices','memory'):(OUT/d).mkdir(exist_ok=True,parents=True)
    batch=sample()
    samplefile=OUT/'sample.csv'
    if samplefile.exists():
        assert batch==[tuple(r) for r in csv.reader(samplefile.read_text(encoding='utf-8-sig').splitlines())]
    else:
        with samplefile.open('w',encoding='utf-8-sig',newline='') as fp:csv.writer(fp).writerows(batch)
    env=s.dotenv_values('../../.env')
    s.model=env['THEME_MODEL']
    s.client=s.OpenAI(api_key=env['OPENAI_API_KEY'],timeout=100,max_retries=0)
    start=time.monotonic()
    with ThreadPoolExecutor(8) as pool:list(pool.map(one,batch))
    s.save(OUT/'manifest.json',{c:hashlib.sha256((OUT/(c+'.json')).read_bytes()).hexdigest() for c,_,_ in batch})
    print('seconds',round(time.monotonic()-start))
