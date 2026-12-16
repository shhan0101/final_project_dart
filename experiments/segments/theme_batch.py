import sys
if '--single' not in sys.argv:sys.argv.append('--single')
import theme50 as t
from theme50 import *
from dotenv import dotenv_values
from openai import OpenAI
batch=Path('results/theme765')
(batch/'single').mkdir(exist_ok=True,parents=True)
current={x['code']:x['receipt'] for x in read('results/2026Q3/reports.csv')}
pending=collections.defaultdict(list)
for row in read('results/etf_theme_pending_2026Q3.csv'):pending[row['company_code']].append(row)
def classify(item):
 code,rows=item
 cached=batch/'single'/(code+'.json')
 if cached.exists():
  if '--refresh' not in sys.argv or not (batch/(code+'.json')).exists():return
  if json.loads(cached.read_text(encoding='utf8'))['receipt']==json.loads((batch/(code+'.json')).read_text(encoding='utf8'))['source']:return
 r=rows[0]
 blocks={}
 n=current.get(code,'') if r['is_fallback']=='0' else ''
 if n:
  blocks=retrieve(rows,parse({'receipt':n}))
  n='DART '+n
 elif r['source']!='EPIC':
  n=r['source_path']
  blocks={str(i):[x['source_cell'],x['segment_name'],x['segment_name']+' | '+x['evidence'][:900]] for i,x in enumerate(rows)}
 elif (batch/(code+'.json')).exists():
  doc=json.loads((batch/(code+'.json')).read_text(encoding='utf8'))
  n=doc['source']
  blocks=doc['blocks']
 elif r['is_fallback']=='1' and code in current:
  blocks=retrieve(rows,parse({'receipt':current[code]}))
  n='DART '+current[code]+' (사업 설명 참조)'
 elif '--fallback' in sys.argv:n='에픽 매출 행'
 else:return
 for i,x in enumerate(rows):
  blocks['S'+str(i)]=['매출 항목',x['source_cell'],x['segment_name']]
 t.segs[code]=rows
 instr=prompt.replace('2026년 3분기 에픽',r['source_period']+' '+r['period_basis'])+' S로 시작하는 ID는 매출 항목명이다. 실제 사업이 구체적인 항목명으로 확인되면 인용 가능. 불명확한 항목은 기타로 처리한다. 다른 자료가 있으면 우선 인용. 공시 외 자료를 공시로 표현하지 말 것. 사업 참고자료의 출처와 시점은 '+n+'이다. 과거 자료의 금액을 이번 분기 매출로 해석하지 않는다.'
 t.run(dict(code=code,company=r['company_name'],receipt=n),blocks,instr)
if __name__=='__main__':
 env=dotenv_values('../../.env')
 t.model=env['THEME_MODEL']
 assert t.model=='gpt-6-luna'
 t.client=OpenAI(api_key=env['OPENAI_API_KEY'],timeout=100,max_retries=2)
 t.out=batch
 with concurrent.futures.ThreadPoolExecutor(8) as pool:
  jobs={pool.submit(classify,item):item[0] for item in pending.items()}
  for j in concurrent.futures.as_completed(jobs):
   if j.exception():print('ERROR',jobs[j],type(j.exception()).__name__,flush=True)
  if '--watch' in sys.argv:
   import time
   seen=set()
   for _ in range(25):
    ready=[c for c in pending if c not in seen and (batch/(c+'.json')).exists() and not (batch/'single'/(c+'.json')).exists()]
    seen.update(ready)
    for j in concurrent.futures.as_completed([pool.submit(classify,(c,pending[c])) for c in ready]):
     if j.exception():print(type(j.exception()).__name__,flush=True)
    if (batch/'done.flag').exists():break
    time.sleep(5)
 print('completed',len(list((batch/'single').glob('*.json'))))
