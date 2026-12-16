from etf_universe import *
read=s.read
u=read(ROOT/'universe.json')
r=rows(ROOT/'review.csv')
m=[v for v in r if v['한경판정']=='미확정']
def get(v,k='python'):return read(ROOT/k/(v['코드']+'.json'))
from etf_period_scan import Filing,parse,classify,verify,flat,clean,re
def inspect(v):
 a=get(v);f=Filing(a['code'],a['receipt']);st=a['statement'];results=[]
 for tid,reason in a['trace']:
  t=f.tables[tid]
  try:
   vfy=verify(t,parse(t,classify(t))[1])
   results.append([tid,reason,vfy.get('state'),vfy.get('flags'),vfy.get('amount'),vfy.get('ref'),vfy.get('diff'),t.text[:110],vfy.get('reason')])
  except Exception as e: results.append([tid,reason,str(e),[],None,None,None,t.text[:110],''])
 return results
out={v['기업']:inspect(v) for v in m if v['단계'] in ('누적 일치 표 미확보','누적 기준 없음')}
s.save(ROOT/'diagnostics.json',out)
