from pathlib import Path
import json
j=Path('results/CJ_2026Q3')
o=j/'tree_luna'
def load(p):return json.loads(p.read_text(encoding='utf8'))
a=load(j/'luna_blind/answer.txt')['사업부목록']
def costs(us):
 x=sum(v['input_tokens'] for v in us);y=sum(v['output_tokens'] for v in us)
 wr=sum(v['input_tokens_details'].get('cache_write_tokens',0) for v in us)
 ca=sum(v['input_tokens_details'].get('cached_tokens',0) for v in us)
 return [len(us),x,y,x+y,wr,ca,round((.1*(x-wr-ca)+.125*wr+.01*ca+.5*y)/1e6,9)]
old=load(j/'explore/all.json')
new=[load(f)['usage'] for f in sorted(o.glob('call*.json'))]
separate=[v for i in range(4) for v in load(j/f'explore/one{i}.json')['usage']]
pricing={'기존 회사 일괄':costs(old['usage']),'기존 사업부별':costs(separate),'신규 2단계':costs(new)}
m=j/'tree_multi'
def costfull(u):
 v=costs([u]);i,o,w,c=v[1],v[2],v[4],v[5]
 if i>272000:v[-1]=round((2*(.1*(i-w-c)+.125*w+.01*c)+.75*o)/1e6,9)
 return v
full=load(j/'luna_blind/response.json')['usage']
current=load(m/'reviewed.json')
if 'candidate_sum' not in current['checks'][0]:
 import cj_fair_report
 raise SystemExit(0)
last=load(o/'final.json')
multiple=[load(p)['usage'] for p in sorted(m.glob('call*.json'))]
from cj_multi_view import table
import zipfile,csv
p=load(m/'parents.json')
assert all((r['총매출'],r['내부매출차감액'],r['순매출'])==(s['gross'],s['removal'],s['net']) for r,s in zip(a,p,strict=True))
price={'전체 XML 1회':costfull(full),'회사 일괄 탐색':pricing['기존 회사 일괄'],'사업부별 탐색':pricing['기존 사업부별'],'이전 2단계':costs(new),'이번 복수 태그':costs(multiple)}
print(price)
print('price change',price['이번 복수 태그'][-1]/costs(new)[-1]-1)
print('token change',46335/45247-1)
mix=[];strict=[]
for i,(x,y) in enumerate(zip(last['checks'][:4],current['checks'],strict=True)):
 net=a[i]['순매출'];total=a[i]['총매출']
 v=x['candidate_sum'];u=y['candidate_sum']
 mix.append([a[i]['사업부'],net,v,u,f'{v/net:.2%}',f'{u/net:.2%}',u-net])
 strict.append([a[i]['사업부'],net,y['net']['subtotal'],total,y['gross']['subtotal'],y['raw'] or None,'미확정'])
 print(mix[-1])
assert all(not y[key]['match'] for key in ('net','gross') for y in current['checks'])
assert len({r['ref'] for r in current['items']})==len(current['items'])
print(sum(abs(x[2]-x[1]) for x in mix),sum(abs(x[3]-x[1]) for x in mix))
headers=['사업부 CJ순매출 이전후보합 신규후보합 이전비율 신규비율 신규차이','사업부 CJ순매출 회사순매출부분합 CJ총매출 회사총매출부분합 기준미상 완전검산','방식 호출 입력 출력 총토큰 캐시쓰기 캐시읽기 예상USD']
data=[mix,strict,[[k,*v] for k,v in price.items()]]
names=['sums','basis','price']
for n,h,rs in zip(names,headers,data):
 with (m/(n+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  writer=csv.writer(f);writer.writerow(h.split());writer.writerows(rs)
blocks=[table(h,r) for h,r in zip(headers,data)]
newpage="""<section><h2>사업부별 합계 비교</h2><p>직전 2단계 실험과 이번 실험에서 기타를 뺀 4개 사업부만 비교합니다. 완전 검산은 두 실험 모두 0/4입니다. 매출 후보는 16건에서 18건으로 늘었습니다.</p>
<p><b>아래 비율은 정확도가 아닙니다.</b> 각 공시 행에서 순매출, 기준 미상, 총매출 순으로 하나만 선택해 더한 참고액을 CJ 순매출로 나눴습니다. 표시 단위는 백만원이며 차이는 신규 후보 합계에서 CJ 순매출을 뺀 값입니다.</p>"""+blocks[0]+"""<p>극장 매점 242,131과 광고 117,367이 추가됐습니다. 핵심소재는 식품·생명공학에 걸쳐 미배분, 건설은 사업군 충돌로 제외했습니다.</p>
<h2>기준을 분리한 검산</h2><p>하위 회사의 순매출과 총매출은 각자 연결 범위가 다릅니다. 부분합을 서로 더하지 않습니다.</p>"""+blocks[1]+"""<h2>실제 사용량과 예상 요금</h2>"""+blocks[2]+"""<p>기존 실험은 저장된 응답을 비교했습니다. 전체 XML 1회는 상위 총매출·내부차감·순매출 5개 부문 모두 공시와 일치합니다. 하위 51행 중 49행에 금액이 있으나 중복·차감·서로 다른 연결 범위가 섞여 있습니다.</p>
<p>이번 실험은 CJ 공시에서 미리 검토한 8개 표와 28개 셀 키를 사용했습니다. Luna가 혼합으로 표시한 건 중 동일 부문에 속한 복수 태그를 응답 후 Python에서 한 번씩 포함했습니다. 임의 배분은 하지 않았습니다.</p></section>"""
page=(m/'index.html').read_text(encoding='utf8')
(m/'compare.html').write_text(page.replace('</section>','</section>'+newpage,1),encoding='utf8')
with zipfile.ZipFile(m/'CJ_multi.zip','w',zipfile.ZIP_DEFLATED) as z:
 for n in ['compare.html','multi.sqlite','tags.csv','plan.json','reviewed.json','reviewed_rounds.json','facts.json','parents.json','final.json']+[k+'.csv' for k in names]:
  z.write(m/n,n)
with zipfile.ZipFile(m/'CJ_multi.zip') as z:assert z.testzip()==None
