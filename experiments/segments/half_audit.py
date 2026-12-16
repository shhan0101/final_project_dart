from code765 import *
import csv,collections,re
from collections import Counter
w=root/sys.argv[1]
def data(p):return list(csv.DictReader(open(w/p,encoding='utf-8-sig')))
co={x['코드']:x for x in data('companies.csv')}
hk=read(w/'fsq.json')
bad=[c for c,x in co.items() if x['합계판정']=='미확정' and x['접수번호']]
def out(c):return read(w/'output'/(c+'.json'))

from statistics import mean
from collections import defaultdict
from code765_key import verify
verify(w)
ss=defaultdict(list)
for x in data('paths/sales.csv'):ss[x['코드']].append(x)
def norm(n):return re.sub(r'\s','',n)
adj=re.compile('내부거래|연결조정|부문간제거|조정사항|연결제거|내부매출|상계|매출할인|조정액')
generic=re.compile(r'^(?:전사|연결실체,?영업부문|보고부문|영업부문|합계|전체|총계|소계|매출액|총매출액|영업수익|수익|연결매출액|구분)$')
results=[]; groups=defaultdict(list)
for c,d in co.items():
 a=ss[c];b=hk[c].get('rows',[])
 assert len(a)==int(d['추출행'])
 valid=d['합계판정']=='합계 일치' and b and all(t is not None for n,t,i in b)
 sales=[x for x in a if not x['조정'] and not adj.search(norm(x['원래명칭']))]
 ref=[n for n,t,i in b if not adj.search(norm(n))]
 top=[norm(x['사업부문']) for x in sales]
 complete=bool(top and ref and all(n and not generic.fullmatch(n) for n in top))
 names=set(top) if complete else set()
 hn=set(map(norm,ref))
 net=[x for x in sales if int(x['금액원'])!=0]
 flags=[]
 if a and len(a)==1:flags.append('원문 1행')
 if a and len(net)==1 and len(hn)>1:flags.append('한경 복수·실질 1행')
 if any(generic.fullmatch(norm(x['표시명'])) for x in sales):flags.append('총액·공통명')
 if a and any(abs(int(x['금액원'])-int(d['추출원']))<=abs(int(d['추출원']))*.001 for x in sales) and len(hn)>1:flags.append('한경 복수·단일 행이 합계 근접')
 if valid:
  groups['전체 원문'].append((len(a),len(b)))
  if complete:
   groups['상위명 확인'].append((len(names),len(hn)))
   if len(names)==1 and len(hn)>1:flags.append('상위명 1개·한경 복수')
  if d['분류']=='사업부':groups['사업부 원문'].append((len(a),len(b)))
 results.append(dict(기업=d['기업'],코드=c,합계=d['합계판정'],분류=d['분류'],행비교=d['행비교'],추출행=len(a),한경행=len(b),행차이=len(a)-len(b) if valid else '',상위명수=len(names) if complete else '',한경조정제외명수=len(hn) if hn else '',검토=' / '.join(flags),부문=' | '.join(sorted(names)),공시표시명=' | '.join(x['표시명'] for x in a),한경=' | '.join(n for n,t,i in b),공시표=d['표'],미확정=d['미확정사유'],원문='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+d['접수번호'] if d['접수번호'] else ''))
for key,r in groups.items():
 print(key,len(r),mean(x for x,y in r),mean(y for x,y in r),mean(abs(x-y) for x,y in r),Counter((x>y)-(x<y) for x,y in r))
for flag in ['총액·공통명','한경 복수·실질 1행','합계 근접','상위명 1개']:
 print(flag,[d['기업'] for d in results if flag in d['검토']][:25],sum(flag in d['검토'] for d in results))
with (w/'segment_audit.csv').open('w',encoding='utf-8-sig',newline='') as fp:
 writer=csv.DictWriter(fp,fieldnames=results[0]);writer.writeheader();writer.writerows(results)

