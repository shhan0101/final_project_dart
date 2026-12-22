"""Evaluation only. Frozen September YTD trial vs three FS-Q quarters, no model calls."""
from pathlib import Path
import json,hashlib,collections
def pinned(p,h):
 b=p.read_bytes()
 if hashlib.sha256(b).hexdigest()!=h:raise ValueError(p)
 return b
base=Path('results')
key='611a882a8897bc323dbbfb82a9fd3dd06b82b22c7403e2004914a0729e4754ee'
pk='cf276b51a24f759821694948c5828dfc18f58ca49760a66677e0e7efe1f0d51d'
h='7ca3d7d222964d7d286e1e85b4f5abb200fc95131f832355bba9a82cec314418'
d=base/'all_table_candidates'/key/'trial50'
snap=json.loads(pinned(d/('packets-'+pk+'-gpt-6-luna')/('keep-rounded-'+h+'.json'),h))
rs=snap['results']
assert len(rs)==len(set(x['code'] for x in rs))==50
meta={r['code']:r for r in map(json.loads,pinned(d.parent/'filings.jsonl',key).splitlines()) if r['code'] in {x['code'] for x in rs}}
import openpyxl,io
p=json.loads(pinned(d/('packets-'+pk+'.json'),pk))['packets']
packets={t['payload']['code']:t['lookup'] for t in p}
assert set(packets)==set(meta) and snap['input']==pk
scales={'원':1,'천원':1000,'백만원':10**6,'억원':10**8}
for rec in rs:
 g=rec['result']['selected']
 st=meta[rec['code']]['statement']
 assert st['TQA']>0 and len(set(x['cell'] for x in g['rows']))==len(g['rows'])>=2
 assert sum(x['won'] for x in g['rows'])==st['TQA']+g['gap']
 assert abs(g['gap'])*2<=(len(g['rows'])+1)*scales[g['unit']]
def load(c):
 f=base/('epic_excel' if meta[c]['market']=='KOSPI' else 'epic_excel_kosdaq')/(c+'.xlsx')
 if not f.exists():return [],None
 raw=f.read_bytes()
 w=openpyxl.load_workbook(io.BytesIO(raw),data_only=True,read_only=True)
 assert str(w['Cover']['D9'].value).removeprefix('A')==c
 q=list(w['FS-Q'].iter_rows(max_row=65,max_col=58,values_only=True))
 w.close()
 return q,hashlib.sha256(raw).hexdigest()
out=base/'evaluation_only'/('review50-'+h[:12])
out.mkdir(exist_ok=True)
cache=out/'reference.json'
if not cache.exists():
 data={}
 for c in meta:
  q,digest=load(c)
  data[c]=dict(sha=digest,rows=[[r[1],*r[55:58]] for r in q])
 cache.write_text(json.dumps(data,default=str,ensure_ascii=False),encoding='utf8')
data=json.loads(cache.read_bytes())
import re,csv
from decimal import Decimal
def money(v):return '—' if v is None else f'{v/1e6:,.2f}'
def won(x):return round(Decimal(str(x))*1000000) if type(x) in (int,float) else None
def norm(s):return re.sub(r'사업부문|사업부|부문|사업|[ ()]','',s).lower()

def pair(left,ref):
 pairs={};used=set()
 for mode in ('명칭','금액 유사'):
  for j,x in enumerate(left):
   if j in pairs:continue
   def match(x,b):
    i,n,a=b
    if mode=='명칭':return norm(n)==norm(x['name']) and bool(norm(n))
    return a and abs(x['won']-a)<=abs(a)*.01
   opts=[b for b in ref if b[0] not in used and match(x,b)]
   if len(opts)==1 and sum(match(y,opts[0]) or 0 for k,y in enumerate(left) if k not in pairs)==1:
    pairs[j]=(opts[0],mode);used.add(opts[0][0])

 hits={j for j,((_,_,v),_) in pairs.items() if v is not None and abs(left[j]['won']-v)*100<=abs(v)}
 return pairs,hits,bool(left) and len(hits)==len(left)==len(ref)
def summarize(left,ref):
 grouped=collections.Counter()
 for x in left:grouped[re.sub(r'\s+','',x['name'])]+=x['won']
 return pair([dict(name=n,won=v) for n,v in grouped.items() if v],[b for b in ref if b[2]!=0])[2]
report=[];details=[]
for rec in rs:
 c=rec['code'];r=meta[c];res=rec['result'];g=res['selected'];s=r['statement'];q=data[c]['rows']
 original,sha=load(c)
 assert sha==data[c]['sha'] and q[8:40]==[[row[1],*row[55:58]] for row in original[8:40]]
 assert '백만원' in q[6][0] and [str(x)[:7] for x in q[6][1:]]==['2026-03','2026-06','2026-09']
 assert sum(x['won'] for x in g['rows'])==s['TQA']+g['gap']
 def amount(x):
  a=list(map(won,x[1:]))
  return sum(a) if None not in a else None
 total=amount(q[8])
 assert q[8][0] in ('매출액','영업수익') and q[10][0] in ('사업부별 매출액','매출총이익')
 stop=next(i for i,x in enumerate(q) if x[0]=='매출총이익')
 ref=[];group='';flags=set()
 for i,x in enumerate(q[11:stop],12):
  n=str(x[0] or '').strip();a=amount(x)
  if n.startswith('(') and all(y is None for y in x[1:]):group=n
  if group:flags.add(group)
  if group in ('(지역별)','(구분류 기준)') or n.startswith('- '):continue
  if any(y is not None for y in x[1:]):ref.append((i,n,a))
 left=list(g['rows'])
 pairs,hits,full=pair(left,ref)
 grouped=summarize(left,ref)
 miss=any(v is None for _,_,v in ref)
 checked=sum(v for _,_,v in ref) if ref and not miss else None
 diff=(s['TQA']-total) if total else None
 ratio=abs(diff)*100/abs(total) if total else None
 bad=checked is not None and total and abs(checked-total)*100>abs(total)
 quality='구간 없음' if not ref else '분기 결측' if miss else '합계 차이 1% 초과' if bad else '합계 1% 이내'
 status='자료 없음' if not ref else '원본 근접' if full else '동일명 합산·0원 제외 후 근접' if grouped else '추가 검토'
 options=packets[c]
 assert options[str(res['number'])]['rows']==left
 anyraw=any(pair(candidate['rows'],ref)[2] for candidate in options.values())
 anygrp=any(summarize(candidate['rows'],ref) for candidate in options.values())
 report.append(dict(후보수=len(options),원본근접후보존재=anyraw,정리후근접후보존재=anygrp,회사=r['name'],종목코드=c,선택='가중치' if res.get('source') else '모델',표=g['table'],공시범위=s['scope'],공시전사원=s['TQA'],선택표잔차원=g['gap'],한경전사원=total,전사차이원=diff,전사절대오차율pct=ratio,한경상위행합원=checked,한경검산=quality,별도표기='별도' in str(flags),사업부평가=status,공시행=len(left),한경행=len(ref),근접행=len(hits),금액만대응=sum(pairs[j][1]=='금액 유사' for j in hits),접수번호=r['receipt'],한경SHA=sha))
 for j,x in enumerate(left):
  (i,n,v),mode=pairs.get(j,(('','',None),'미대응'))
  details.append([r['name'],c,g['table'],x['cell'],x['name'],x['won'],i,n,v,mode,j in hits])
 for i,n,v in ref:
  if i not in {b[0] for b,_ in pairs.values()}:details.append([r['name'],c,g['table'],'','','',i,n,v,'미대응',False])

with (out/'ytd_companies.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 w=csv.DictWriter(fp,fieldnames=list(report[0]))
 w.writeheader()
 w.writerows(report)
with (out/'ytd_rows.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 w=csv.writer(fp)
 w.writerow(['회사','종목코드','선택표','DART셀','DART명','DART원','FS-Q행','한경명','한경원','대응근거','1%이내'])
 w.writerows(details)
summary=collections.Counter(x['사업부평가'] for x in report)
print(summary)
assert len(report)==50
for field in ['원본근접후보존재','정리후근접후보존재']:
 print(field,sum(x[field] for x in report))
print('both',sum(x['원본근접후보존재'] or x['정리후근접후보존재'] for x in report))

manifest=dict(selection=h,packets=pk,filings=key,script=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
 outputs={n:hashlib.sha256((out/n).read_bytes()).hexdigest() for n in ('ytd_companies.csv','ytd_rows.csv')},period='2026-01/09 TQA',retries=0)
(out/'ytd_manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
