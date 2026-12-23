"""ETF Q3 universe, reusing public filing-only selection snapshots when available."""
from pipeline_paths import PROJECT_ROOT, RESULTS, DART_ARCHIVE
import select_only50 as s
from pathlib import Path
import csv,time,sys
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
ROOT=(RESULTS / 'etf_q3_gate')
XML=DART_ARCHIVE
def rows(p):
    with open(p,encoding='utf-8-sig') as fp:return list(csv.DictReader(fp))
def universe():
    companies={r['company_code']:dict(code=r['company_code'],name=r['company_name']) for r in rows(RESULTS / 'etf_theme_scope_2026Q3.csv')}
    periods={('2025.12','사업'):'annual',('2026.03','분기'):'q1',('2026.06','반기'):'half',('2026.09','분기'):'q3'}
    for r in rows(XML/'xml_index.csv'):
        c=r['종목코드']
        if r['구분']!='본문' or c not in companies:continue
        d=companies[c];key=periods.get((r['결산기'],r['종류']))
        if not (XML/r['경로']).is_file():continue
        if key:
            d[key]=max(d.get(key,''),r['접수번호'])
            if key=='q3':d['name']=r['회사']
        else:d['other']=d.get('other','')+r['결산기']+r['종류']+' '
    return companies
def api():
    env=s.dotenv_values(PROJECT_ROOT / '.env')
    s.model=env['THEME_MODEL']
    assert s.model=='gpt-6-luna'
    s.client=s.OpenAI(api_key=env['OPENAI_API_KEY'],timeout=100,max_retries=0)
def source(c):
    for folder in ['holdout100','table_python50','etf_q3_gate']:
        p=RESULTS/folder/'choices'/(c+'.json')
        if p.exists():
            log=p.parent.parent/'memory'/p.name
            if folder=='table_python50':log=(RESULTS / 'table_duo50/memory')/p.name
            return p,log
    return None,None
def one(d):
    c=d['code']
    try:
        s.select((c,d['name'],d['q3']))
    except Exception as e:
        s.save(ROOT/'choices'/(c+'.json'),dict(code=c,company=d['name'],receipt=d['q3'],error=type(e).__name__+' '+str(e)[:60]))
if __name__=='__main__':
    for sub in ['choices','memory']:(ROOT/sub).mkdir(parents=True,exist_ok=True)
    u=universe()
    print(len(u),{k:sum(k in d for d in u.values()) for k in ['annual','q1','half','q3']},[d for d in u.values() if 'q3' not in d],flush=True)
    s.save(ROOT/'universe.json',u)
    new=[d for c,d in u.items() if 'q3' in d and not source(c)[0]]
    print('new',len(new),flush=True)
    if '--select' in sys.argv:
        api();s.OUT=ROOT;s.LOG=ROOT/'memory'
        started=time.monotonic()
        with ThreadPoolExecutor(14) as pool:list(pool.map(one,new))
        print('seconds',int(time.monotonic()-started))
