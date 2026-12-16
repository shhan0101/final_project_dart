"""Label and replay amount matches. Separate review queue, never change confirmed figures."""
from anchor import *
from functools import lru_cache
from verify_selected import won
w=root/sys.argv[1];d=w/'anchor';res=read(d/'result.json')
u=read(w/'universe.json')
from external_q3 import valid_period
from child_check import amount
@lru_cache(2)
def get(c):return read(d/'full'/(c+'.json'))
def groups():
 for c,rs in res.items():
  for t,b in get(c).items():
   if b['separate'] or not any(ax!='cell' and len(ks)<=60 and rs[j]['state']=='미확정' for j,ax,ks,val in b['matches']):continue
   g=grid(b)
   for j,axis,ks,val in b['matches']:
    r=rs[j]
    if r['state']!='미확정' or axis=='cell' or len(ks)>60:continue
    if b['separate'] or any(not valid_period(b,g,k) for k in ks):continue
    paths=[g.left(*pos(k)) if axis=='V' else g.head(*pos(k)) for k in ks]
    labels=['/'.join(g.val(l) for l in path if g.val(l)) for path in paths]
    yield c,r,t,b,axis,ks,val,labels

allg=list(groups())
print(len(allg),len(set((c,r['parent']) for c,r,*_ in allg)))

from anchor import alias,INVALID,good,total
def propose(c,r,t,b,ax,ks,val,ls):
 if set(t+':'+k for k in ks)&set(r['refs']):return
 if re.search('수출|내수|국내|해외|국외|외국|지역|아시아|유럽|국가|이전시기|한시점|기간에걸쳐|영업이익|비용|원가|부채|자산|조정|부문간|내부거래|북미|거래처|고객별|판매경로|주요고객|법인세|시점에|기간에|관급|민간|별도기준|채권|재고|특수관계|종속기업|관계기업|수주|연구개발|투자현황|지분법|타법인', ''.join(ls)+b['section']+b['pre'][-45:]):return
 g=grid(b);v=g.val
 paths=[g.left(*pos(k)) if ax=='V' else g.head(*pos(k))for k in ks]
 cross=g.head(*pos(ks[0])) if ax=='V' else g.left(*pos(ks[0]))
 hdr=''.join(v(l)for l in cross)
 ctx=flat(b['section']+b['pre'][-80:]+''.join(list(b['cells'].values())[:14]))
 if not re.search('매출|수익|품목|주요제품|제품과용역|영업수입',ctx+hdr):return
 if not (re.search('당기|당분기|2026|누적|3분기',hdr+flat(b['pre'][-70:])) or all(b['spans'][k].get('ACONTEXT','').startswith('CFY2026dTQA')for k in ks)):return
 if re.search('3개월|반기|비율|구성비|이익|자산|부채|원가|비용|비중|수량|전기|전년|전분기|2025',hdr):return
 if ax=='H' and len(set(re.findall(r'제\d+기|20\d\d년',''.join(ls))))>1:return
 p=alias(r['parent'].split(' / ')[-1])
 linked=bool(p and p not in ('기타','공통') and (any(alias(v(l))==p for l in cross) or all(any(alias(v(l))==p for l in path)for path in paths)))
 for col in reversed(range(1,min(pos(k)[1 if ax=='V' else 0]for k in ks))):
  labels=[g.at(pos(k)[0],col) if ax=='V' else g.at(col,pos(k)[1]) for k in ks]
  if any(not l or not good(v(l)) or INVALID.search(v(l)) or alias(v(l))==p or re.search(r'주식회사|Ltd|S\.A\.de|증권$|손해보험$|회사명|Inc\.|Corp\.|㈜|\(주\)|[0-9]{4}년|^제\d+기|^["〃]+$|^[0-9.,-]+$|%|시장부문|시기|소재지|합계|시점|거래처|단순투자|장부|매입|감가|회계|요약|계약자산',v(l)) for l in labels):continue
  if len(set(v(l)for l in labels))<2:continue
  if ax=='V' and re.search('회사|법인|상표|용도|거래처|비고', ''.join(v(g.at(i,col))for i in range(1,min(5,pos(ks[0])[0])))):continue
  return linked,[v(l)for l in labels]
pick={}
for args in allg:
 c,r,t,b,ax,ks,val,ls=args
 p=propose(*args)
 if not p:continue
 linked,names=p
 key=(c,r['parent'])
 if key in pick and (pick[key]['linked'],pick[key]['delta']==0)>=(linked,val==r['amount']):continue
 g=grid(b)
 children=[dict(name=n,amount=amount(g,k,b['unit']),cells=[t+':'+k])for n,k in zip(names,ks)]
 pick[key]=dict(linked=linked,axis=ax,table=t,section=b['section'],unit=b['unit'],children=children,sum=val,delta=val-r['amount'],parent=r['parent'],amount=r['amount'],refs=r['refs'],basis=r['basis'])
out=defaultdict(list);report=[]
for (c,n),z in pick.items():out[c].append(z)
for c,parts in out.items():
 path=xml/c/(u[c]['q3']+'.xml')
 assert sha(path)==read(w/'output'/(c+'.json'))['sha']
 need={z['table']for z in parts};tables={}
 for i,m in enumerate(re.finditer(r'<TABLE\b[^>]*>.*?</TABLE>',path.read_text(encoding='utf-8-sig'),re.S),1):
  if 'T'+str(i)in need:
   t=Table(i,m[0],'','','');_=t.grid;tables[t.id]=t
 for z in parts:
  assert sum(x['amount'] for x in z['children'])==z['sum']
  for x in z['children']:
   ref=x['cells'][0];tid,k=ref.split(':')
   assert won(tables[tid],k,z['unit'])==x['amount']
   report.append([c,u[c]['name'],u[c]['q3'],z['parent'],z['basis'],z['amount'],' '.join(z['refs']),z['sum'],z['delta'],'명칭 일치 후보' if z['linked'] else '금액 일치 후보',z['section'],x['name'],x['amount'],ref])
save(d/'review.json',out)
with (d/'review.csv').open('w',encoding='utf-8-sig',newline='')as f:
 wr=csv.writer(f);wr.writerow('코드 기업 접수번호 사업부 기준 기준매출원 기준셀 합계원 차이원 검토상태 구간 하위항목 금액원 근거셀'.split());wr.writerows(report)
print(len(out),len(report),Counter((z['linked'],z['delta']==0)for z in pick.values()))
