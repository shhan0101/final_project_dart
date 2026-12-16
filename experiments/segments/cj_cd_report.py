"""CJ-specific post-run evaluation. No calls. Reference data is only read here."""
from cj_cd_check import *
from table_search50 import number,flat
from html import escape
import csv
s,tbs=source()
def table(tid):
    i=int(tid[1:]);m=tbs[i-1]
    t=Table(i,m[0],'',clean(s[max(0,m.start()-1200):m.start()])[-160:],'')
    _=t.grid
    return t
def repair(tid,v):
    for no in [int(tid[1:]),int(tid[1:])+1]:
        t=table('T'+str(no))
        if not t.unit=='백만원':continue
        cells=[]
        for k,x in t.cells.items():
            try:
                if number(x)==v:cells.append(k)
            except ValueError:continue
        if len(cells)>1:
            cells=[k for k in cells if '순매출' in t.cells.get(k.split('C')[0]+'C1','')]
        if len(cells)==1:return t.id+':'+cells[0]
    raise ValueError((tid,v))
def price(u):
    d=u['input_tokens_details'];x=u['input_tokens'];w=d['cache_write_tokens'];c=d['cached_tokens']
    return ((.1*(x-w-c)+.125*w+.01*c)*(2 if x>272000 else 1)+u['output_tokens']*(.75 if x>272000 else .5))/1e6
def htmltable(head,rows):
    tr=lambda row:''.join('<td>'+escape(f'{x:,}'if type(x)==int else str(x))+'</td>'for x in row)
    return '<div><table><tr>'+''.join('<th>'+x+'</th>'for x in head.split('|'))+'</tr>'+''.join('<tr>'+tr(r)+'</tr>'for r in rows)+'</table></div>'
def write(name,head,rows):
    with (dest/name).open('w',encoding='utf-8-sig',newline='')as f:
        wr=csv.writer(f);wr.writerow(head.split('|'));wr.writerows(rows)
old=dest.parent/'luna_blind'
b=read(old/'response.json')
cs=[read(dest/f'c{i}.json') for i in range(4)]
parents=read(dest/'parents.json')
ref=list(csv.DictReader((dest.parent/'CJ.csv').open(encoding='utf-8-sig')))[:20]
detail=[];totals=[];panels='';values=[];checks=[]
for i,p in enumerate(parents):
    o=parse(i);sub=0;name=p['사업부'];lines=[]
    for r in o['rows']:
        v=r['amount'];tid=r['table']
        if v!=None:
            actual=repair(tid,v);sub+=v;values.append(v)
            lines.append([r['company'],r['business'],v,tid,actual,r['scope']])
        else:actual='금액 미확인'
        detail.append([name,r['company'],r['business'],v,tid,actual,r['scope'],r['external'],r['note']])
    # Score pre-existing reference units, aggregating the four CGV activities to the original comparison level.
    for x in ref:
        if x['사업군'].replace(' ','')!=name.replace(' ',''):continue
        v=int(x['회사기준백만원'])
        matches=[r for r in o['rows']if r['amount']==v]
        if x['하위사업']=='멀티플렉스':matches=[r for r in o['rows'] if '멀티플렉스' in r['business']]
        assert matches and sum(r['amount'] for r in matches)==v
        checks.append([name,x['회사'],x['하위사업'],v,' · '.join(r['business']for r in matches)])
    totals.append([name,len(lines),p['순매출'],sub,sub-p['순매출'],'일치' if f'{sub:,}' in o['check'] else '재계산 필요'])
    panels+='<details><summary>'+escape(name)+' · '+str(len(lines))+'개 금액</summary>'+htmltable('회사|하위 사업|백만원|C 표|D 확인 셀|연결 범위',lines)+'<p>모델 검산 원문　'+escape(o['check'])+'</p><p>제외 판단　'+escape(' / '.join(o['excluded']))+'</p></details>'
assert len(checks)==20 and len(values)==len(set(values))
assert '사업군' in table('T8').text and '기준일' in table('T7').text
reject=[]
for x in read(dest/'d/ranges.json'):
    t=table(x['tid']);tx=flat(t.text);pre=flat(t.pre)
    if '수출' in tx and '내수' in tx:why='내수·수출 구분'
    elif '채무증권발행실적' in pre:why='채무증권 발행'
    elif '전분기' in tx[:70] and '분기순손익' in tx:why='전분기 순손익'
    elif '2026년(e)' in tx and '성장률' in tx:why='광고시장 연도별 통계'
    elif '비율' in tx and x['axis']=='H':why='금액과 비율 혼합'
    else:raise ValueError(x)
    reject.append([x['seed'],x['tid'],x['cells'][0]+' ~ '+x['cells'][-1],why])
print(Counter(x[-1]for x in reject),totals)
write('rows.csv','사업부|회사|하위사업|백만원|C표|D근거셀|기준|그룹외부확정|비고',detail)
write('check.csv','사업부|기존회사|기존항목|기준백만원|C 대응',checks)
write('rejected.csv','기준사업|표|셀|제외사유',reject)
cost=sum(price(x['usage']) for x in cs);bc=price(b['usage'])
doc="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>CJ 2026 Q3 · 사업부별 Luna 검증</title>
<style>body{font:15px/1.7 'Malgun Gothic',sans-serif;margin:auto;max-width:1160px;background:#f3f6f8;color:#133348;padding:3%}header,section,details{padding:18px;background:white;border-radius:12px;margin:12px 0}header{background:#14374c;color:white}h1,h2{margin:0 0 8px}h2,summary{color:#07685b}summary{font-weight:bold;cursor:pointer}table{border-collapse:collapse;width:100%;min-width:720px}td,th{padding:9px;text-align:left;border-bottom:1px solid #dbe6ee}th{background:#edf4f8}div{overflow:auto}a{color:#04668d}b{color:#a34c11}</style>
<header>001040　 /　 2026년 1~9월 누적　 /　 백만원<h1>CJ 사업부별 매출 검증</h1>기타를 뺀 4개 사업부 · 회사별 참고 금액 23개 · 추가 세분화 0개</header>
<section><h2>세 방식 비교</h2>"""
doc+=htmltable('방식|Luna 호출|소속·금액 일치|입력 토큰|출력 토큰|예상 비용',[
['B 기존 전체 공시',1,'17 / 20',b['usage']['input_tokens'],b['usage']['output_tokens'],f'＄{bc:.4f}'],
['C 사업부별 6개 구간',4,'20 / 20',sum(x['usage']['input_tokens'] for x in cs),sum(x['usage']['output_tokens'] for x in cs),f'＄{cost:.4f}'],
['D C 응답 재사용','추가 0','20 / 20','추가 0','추가 0',f'총 ＄{cost:.4f}']])
doc+='''<p>기존 수작업 참고액 22개 중 기타 비교용 2개 제외. CGV 멀티플렉스는 4개 판매액을 합쳐 1건으로 비교했다. B는 두 사업군에 중복 기재한 경우도 제외했다. 입력 범위와 프롬프트가 달라 단순 호출 횟수의 효과로 해석할 수 없다. 캐시 쓰기 포함 추정 비용이다.</p></section>
<section><h2>C 결과를 D에서 재검산</h2>'''
doc+=htmltable('사업부|금액 행|그룹 순매출|참고액 합|합 − 순매출|모델의 덧셈',totals)
doc+='''<p><b>4개 사업부 모두 CJ 외부매출 배분 보류.</b> 회사마다 내부거래를 제거하는 범위가 다르다. 미디어 합계는 3,849,596에서 3,908,396으로 정정했다. 대한통운 3건의 금액 셀은 T212 다음의 T213에서 확인했다. 사업군 소속 표는 T7 다음의 T8이다. 표 번호는 XML 순서다.</p></section>'''
doc+=panels+'<details><summary>D 추가 합산 후보 17건과 제외 이유</summary>'+htmltable('기준 사업|표|셀|제외 이유',reject)+'</details>'
doc+='<section>공시 표 1,166개 중 금액 단위를 인식한 505개에서 연속된 양수 구간의 합을 검사했다. 별도 구간과 음수 조합은 제외했다. 추가 통과가 없어 다음 단계 탐색은 종료했다.<p><a href="rows.csv">전체 행</a>　<a href="check.csv">기준 대조</a>　<a href="prompt.txt">프롬프트</a>　<a href="../find_CJ.html">공시 원문</a>　<a href="../luna_blind/check.html">기존 B</a></p></section></html>'
(dest/'index.html').write_text(doc,encoding='utf8')
print(cost,bc,1-cost/bc)

