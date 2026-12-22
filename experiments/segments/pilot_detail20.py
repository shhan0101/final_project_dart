"""Isolated 2026 Q3 DART detail pilot. Never writes to existing batches."""
import sys,os
from pathlib import Path
from pipeline_paths import *
dest=RESULTS/'detail20_independent_v1'
dest.mkdir(exist_ok=True)
def guard(event,args):
 if event!='open' or not isinstance(args[0],str):return
 p=Path(os.path.abspath(args[0]))
 if p.is_relative_to(dest) or (p.is_relative_to(DART_XML) and p.suffix=='.xml'):return
 if p.is_relative_to(PIPELINE33) and (p.parent.name=='etf728_total_202609' and p.name.startswith(('verification-','test','batch')) or p.name.startswith('frozen-') and p.parent.name.startswith('config-')):return
 if p.is_relative_to(RESULTS) or p.suffix.lower() in {'.csv','.xlsx','.xls','.json','.jsonl','.tsv','.xml','.db','.sqlite','.parquet'}:raise PermissionError(p)
sys.addaudithook(guard)
from detail_pilot import candidates,validate_detail,filing,SCALES,DETAIL,MODEL,obj,enum,array,STR,reconcile,won
from concurrent.futures import ThreadPoolExecutor
from dotenv import dotenv_values
from openai import OpenAI
from pipeline_paths import *
import json,hashlib
def read(p):
 b=p.read_bytes()
 assert hashlib.sha256(b).hexdigest()==p.stem.split('-')[-1]
 return json.loads(b)
d=PIPELINE33/'etf728_total_202609'
R={}
for f in read(next(d.glob('verification-*')))['parts']:
 z=read(d/f)
 for run,file in set((s[1],s[2]) for s in z['sources']):
  xs=read(next((PIPELINE33/run).glob('config-*/'+file)))['results']
  for x in xs:
   if x['level']=='SEGMENT' and x.get('details'): R[x['code']]=x
codes=['001040','005930']
pool=sorted((c for c,x in R.items() if c not in codes and x['scope']=='연결' and len(x['details'])<=5),key=lambda c:hashlib.sha256(('detail20'+c).encode()).digest())
for cond in (lambda x:x['basis']['status']=='verified',lambda x:any(e['children'] for e in x['details']),lambda x:not any(e['children'] for e in x['details'])):
 codes.extend([c for c in pool if c not in codes and cond(R[c])][:6])
codes.extend([c for c in pool if c not in codes][:20-len(codes)])

assert len(set(codes))==20
def digest(b):return hashlib.sha256(b).hexdigest()
def encode(v):return json.dumps(v,sort_keys=True,ensure_ascii=False).encode()
def freeze(name,v):
 b=encode(v)
 path=dest/(name+'-'+digest(b)+'.json')
 if not path.exists():
  with path.open('xb') as f:f.write(b)
 return path
prompt=DETAIL.replace('같은 재무제표 범위와 내부거래 처리 기준','같은 재무제표 범위')+"""
한 사업부에 대해 표별 기준이 다른 경우 각각 독립적인 선택을 반환한다. 기준별 최대 한 표, 한 표 안에 서로 다른 기준을 섞지 않는다.
source는 원표와 동일 기준, gross는 총매출, external은 외부고객, internal은 내부거래만 의미한다. 명시적 표제·주석·행열 등 근거를 reason에 적는다.
금액이 같다는 이유만으로 기준이나 사업부를 추측하지 않는다. 미확인 기준, 항목 없는 경우 selections=[]로 보류한다. 차액 보정 및 임의 조합 금지."""
client=OpenAI(api_key=dotenv_values(SEGMENTS.parents[1]/'.env')['OPENAI_API_KEY'],timeout=120,max_retries=0)
cfg=dict(codes=codes,period='CFY2026dTQA',model=MODEL,prompt=prompt,retry=1,limit=12,
         scripts={s:digest((SEGMENTS/s).read_bytes()) for s in ['detail_pilot.py',Path(__file__).name]},
         filings={c:R[c]['filing_sha'] for c in codes})
print(freeze('config',cfg),flush=True)
def ask(payload,schema):
 key=digest(encode([MODEL,prompt,payload,schema]))
 files=list(dest.glob(key+'-*.json'))
 if files:rec=read(files[0])
 else:
  resp=client.responses.create(model=MODEL,store=False,instructions=prompt,input=encode(payload).decode(),max_output_tokens=3000,
             text={'format':dict(type='json_schema',name='decision',strict=True,schema=schema)})
  rec=dict(input=payload,output=resp.output_text,status=resp.status,usage=resp.usage.model_dump())
  freeze(key,rec)
 return dict(key=key,status=rec['status'],usage=rec['usage'],answers=json.loads(rec['output'])['selections'] if rec['status']=='completed' else [])
def view_for(hits):
 out=[]
 for axis in ['amount','name','product','context','sales']:
  for h in [h for h in hits if axis in h['reasons']][:2]:
   if h not in out:out.append(h)
 for h in hits:
  if len(out)>=12:break
  if h not in out:out.append(h)
 return out
def run(c):
 x=R[c];tabs=filing(x);results=[]
 for e in x['details']:
  p=e['parent'];b=x['basis']['segments'][p['value']]
  targets={'source':dict(krw=p['krw'],unit=p['unit'])}
  for k in ['external','internal']:
   if b[k]:
    a=b[k];t=tabs[int(a['table'][1:])];t.grid
    assert abs(won(t,a['cell'],t.unit))==abs(a['krw'])
    if a['krw']:targets[k]=dict(krw=abs(a['krw']),unit=t.unit)
  if x['basis']['status']=='verified' and b['internal'] and b['external']:
   targets['gross']=targets['source']
  hits=candidates(p,tabs,b,independent=True)
  calls=[];choices=[];seen=set()
  for attempt in range(2):
   view=view_for([h for h in hits if h['table'] not in seen])
   if not view:break
   seen.update(h['table'] for h in view)
   payload=dict(company=x['company'],parent=p,scope=x['scope'],targets=targets,candidates=view)
   schema=obj(selections=array(table=enum([0,*[h['table'] for h in view]],'integer'),basis=enum(targets),items=array(label=STR,value=STR),reason=STR))
   call=ask(payload,schema);calls.append(call)
   for a in call['answers']:
    k=a['basis'];tar=targets[k]
    d=validate_detail(dict(p,**tar),tabs,view,dict(status='미확보',children=[],basis=k),a)
    if d['children']:
     d['checks']={role:v['krw']-sum(i['krw'] for i in d['children']) for role,v in targets.items()}
    choices.append(d)
   if any(y['basis']!='internal' and y['status']=='일치' for y in choices):break
  valid=[y for y in choices if y['basis']!='internal' and y['children']]
  best=max(valid,key=lambda y:(y['status']=='일치',{'external':3,'gross':2,'source':1}[y['basis']],len(y['children'])),default={})
  results.append(dict(parent=p,targets=targets,old=e['status'],old_count=len(e['children']),calls=calls,
   candidates={h['table']:h['reasons'] for h in hits},choices=choices,children=best.get('children',[]),
   status=best.get('status','미확보'),basis=best.get('basis'),gap=best.get('gap')))
 reconcile(results)
 out=dict(code=c,company=x['company'],receipt=x['receipt'],sha=x['filing_sha'],details=results)
 freeze('result'+c,out)
 print(c,x['company'],[i['status'] for i in results],flush=True)
 return out
with ThreadPoolExecutor(6) as pool:
 rows=list(pool.map(run,codes))
print(freeze('summary',dict(config=cfg,rows=rows)))
