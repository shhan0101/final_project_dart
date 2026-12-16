"""Offline scored comparison of saved Luna outputs."""
from cj_multi_view import table,folder as m,db
import json,csv,zipfile,sqlite3
from collections import Counter
from pathlib import Path
def load(path):return json.loads(path.read_text(encoding='utf8'))
full=m.parent/'full_fair'
def price(usage):
    x=y=w=c=0;usd=0
    for u in usage:
        i=u['input_tokens'];out=u['output_tokens']
        d=u['input_tokens_details'];wr=d['cache_write_tokens'];ca=d['cached_tokens']
        usd+=((.1*(i-wr-ca)+.125*wr+.01*ca)*(2 if i>272000 else 1)+out*(.75 if i>272000 else .5))/1e6
        x+=i;y+=out;w+=wr;c+=ca
    return [len(usage),x,y,x+y,w,c,round(usd,9),round(1400*usd,2)]
def write(name,header,rows):
    with (m/name).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f);writer.writerow(header.split());writer.writerows(rows)
    return table(header,rows)
parents=load(m/'parents.json')
summary=[];detail=[];checks=[];costs=[];explain=[];rows=[]
for path,name in [(m,'2단계'),(full,'XML 전체')]:
    result=load(path/'reviewed.json')
    files=sorted(m.glob('call*.json')) if path==m else [full/'response.json']
    usage=[load(f)['usage'] for f in files]
    costs.append([name,*price(usage)])
    picked=result['items']
    assert len(set(r['ref'] for r in picked))==len(picked)
    counts=Counter(r['mode'] for r in picked)
    summary.append([name,len(load(path/'plan.json')['children']),len(picked)-sum(bool(r.get('auto')) for r in picked),
                    sum(bool(r.get('auto')) for r in picked),counts['use'],counts['mixed'],counts['hold']])
    for r in picked:
        rows.append([name,r['ref'],r['scope'],r['label'],' / '.join(r['tags']),r['mode'],r['net'],r['gross'],r['raw'],r['why']])
    for x in result['checks']:
        i=x['p'];p=parents[i]['segment']
        group=[r for r in picked if r['mode']=='use' and r['p']==[i]]
        scopes=sorted(set(r['scope'] for r in group))
        for scope in scopes:
            def amt(k):
                values=[r[k] for r in group if r['scope']==scope and r[k] is not None]
                return sum(values) if values else None
            detail.append([name,p,scope,amt('net'),amt('gross'),amt('raw')])
        explain.append([name,p,len(group),x['net']['target'],x['gross']['target'],x['net']['status']])
        for k in ['net','gross']:
            a=x[k]
            checks.append([name,p,k,a['target'],a['subtotal'],a['delta'],a['unresolved'],a['status']])
with sqlite3.connect(m/'multi.sqlite') as conn:
    assert conn.execute("select count(*) from candidates").fetchone()[0]==summary[0][4]
    assert conn.execute("select count(*) from tag where label='기타'").fetchone()[0]==4
    assert conn.execute("select count(*) from reconciliation").fetchone()[0]==8
    assert conn.execute("select sum(external_won) from parent").fetchone()[0]==34621217000000
blocks=[
write('price.csv','방식 호출 입력 출력 합계 캐시쓰기 캐시읽기 예상USD 원화가정',costs),
write('coverage.csv','방식 태그수 선택키 기타자동보완 채택후보 부문간보류 기타보류',summary),
write('sums.csv','방식 사업부 채택후보수 CJ순매출 CJ총매출 순매출검산',explain),
write('basis.csv','방식 사업부 하위회사 회사순액부분합 회사총액부분합 기준미상부분합',detail)]
write('reconciliation.csv','방식 사업부 기준 CJ금액 동일범위부분합 비교차액 미검증대상 상태',checks)
write('both_rows.csv','방식 셀 회사 원문행 태그 상태 순매출 총매출 기준미상 근거',rows)
page=(m/'index.html').read_text(encoding='utf8')
compare="""<section><h2>동일한 CJ 공시로 두 방식 비교</h2>
<p>기존 2단계 응답을 수정한 코드로 재검산하고 전체 XML은 새로 한 번 분석했습니다. 두 방식은 같은 상위 기준과 28개 매출 후보 키를 사용합니다. 기타 사업부는 전사 매출에만 포함합니다.</p>
"""+blocks[0]+"""<small>USD 추정치 · 1달러 1,400원 가정 · 전체 XML은 장문 입력 요율 적용. 캐시 쓰기 포함. 2단계 요금은 이전 실행분입니다.</small></section>
<section><h2>선택한 셀과 검산 결과</h2>"""+blocks[1]+"""<p>선택키는 모델이 제출한 고유 후보 수입니다. 같은 행은 태그가 여러 개여도 한 번만 반영합니다. 채택 후보는 하위 회사 자료이며 CJ그룹 외부매출 확정 건수가 아닙니다.</p>"""+blocks[2]+"""<p>전체 입력은 T199를 선택하지 않았습니다. 두 응답을 본 뒤 T32와 T41의 행 이름과 태그를 추가 점검해 동일한 규칙을 적용했습니다. 전체 입력의 태그 번호 불일치 6개를 보류했습니다.</p></section>
<section><h2>같은 회사와 같은 기준끼리만 합산</h2>"""+blocks[3]+"""<p>대시는 미확인입니다. 하위 회사와 그룹의 연결 범위가 달라 비교 불가능한 차액은 비워 둡니다. 미검증 대상은 신규로 배정한 매출이나 누락 추정치가 아닙니다.</p></section>
<h2>2단계 세부 태그</h2>"""
(m/'compare.html').write_text(page.replace('</section>','</section>'+compare,1),encoding='utf8')
with zipfile.ZipFile(m/'CJ_multi.zip','w',zipfile.ZIP_DEFLATED) as z:
    for n in ['compare.html','tags.csv','price.csv','coverage.csv','basis.csv','sums.csv','reconciliation.csv','both_rows.csv','multi.sqlite','reviewed.json','plan.json','facts.json']:
        z.write(m/n,n)
    for n in ['reviewed.json','manifest.json','prompt.txt','plan.json','response.json']:z.write(full/n,'full/'+n)
with zipfile.ZipFile(m/'CJ_multi.zip') as z:assert z.testzip()==None
print(costs,summary)
