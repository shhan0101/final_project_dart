from tf50_report import *
import zipfile
d=read(base/'web.json')
def data(name):
    with (base/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
companies=data('companies.csv');segments=data('segments.csv');alloc=data('allocation.csv')
assert len(companies)==50 and len(segments)==121 and len(d['cards'])==50
for co in companies:
    if not int(co['상위항목']):continue
    vals=[a for a in alloc if a['코드']==co['코드']]
    assert sum(int(a['금액원']) for a in vals)==int(co['상위합원'])
    assert sum(int(a['금액원']) for a in vals if a['테마']=='미분류')==int(co['미분류원'])
print('완전배분',sum(co['미분류원']=='0' for co in companies))
print('상위',sum(int(s['매출원']) for s in segments),sum(int(s['미분류원']) for s in segments),Counter(s['처리'] for s in segments))
print('테마별',Counter(s['테마'] for s in alloc))
kids=[]
for c in ['039490','064400','139990']:
    for n,x in zip(primary(c),getitems(c),strict=True):
        kids.append([U[c]['name'],c,x['label'],n['won'],tags(x['tags']),','.join(n['refs']),U[c]['q3'],'별도 참고 · 모회사에 합산하지 않음'])
write('children.csv','회사 코드 항목 상위선택원 Luna독립분류후보 원본셀 공시 상태',kids)
page="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>사업부별 테마 검토 | 2026년 3분기</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f9;color:#142f45;font:15px/1.6 system-ui,"Malgun Gothic",sans-serif}main,header>div{max-width:1210px;margin:auto;padding:24px}header{background:#102d44;color:white}header span{color:#86e6d0;font-weight:bold}h1,h2{letter-spacing:-1px;line-height:1.3;margin:12px 0}h2{margin-top:26px}header p{color:#d8e7ee}.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px}.stats div{background:#21435c;padding:14px;border-radius:10px}.stats b{display:block;color:white;font-size:28px}p{margin:7px 0 10px}.card,article{background:white;border:1px solid #d8e3ed;border-radius:12px;margin:10px 0;padding:16px}summary{cursor:pointer;font-weight:600}summary b{font-size:19px}summary p{font-size:15px;font-weight:550;color:#007566;margin-left:18px}small{font-weight:400;color:#526d81}section{padding:14px;margin:12px 0;background:#f6f9fc;border-radius:8px}section summary,a{color:#076497}section p{color:#006658}input,select{background:white;color:inherit;border:1px solid #ccdae4;padding:12px;border-radius:6px;font:inherit;max-width:100%}.ctrl{position:sticky;top:0;background:#f3f6f9;padding:10px 0;display:flex;gap:9px;align-items:center;flex-wrap:wrap}#count{font-weight:700;color:#065b52}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:10px;text-align:left;border-bottom:1px solid #d6e3ec}th{background:#eaf2f7}td:nth-child(3){font-weight:bold;color:#006b61;white-space:nowrap}article{overflow:auto}tr:hover{background:#f2fcfb}li{margin:6px 0}button{cursor:pointer;border:none;background:#134961;color:white;border-radius:6px;padding:12px;font-size:14px}
</style>
<header><div><span>2026년 1–9월　 /　 DART　 /　 30개 테마</span><h1>사업부별 매출과 테마 분류</h1>
<p>고정 표본 50개사 중 자료가 있는 47개사. 공시에서 추출한 매출에 테마를 붙인 실험 결과입니다.</p>
<div class="stats"><div>분석 대상<b>121개</b></div><div>단일로 종료<b>106개</b></div><div>복수 테마 배분<b>7개</b></div><div>분리 제한·추정<b>8개</b></div></div></div></header>
<main><article><b>비중을 읽는 방법</b><p>기업별 비중은 상위 사업부 선택액과 같은 표의 기타 양수 행을 합친 금액 기준입니다. 기타 21개 행은 유지했고 상위 121개에는 포함하지 않았습니다. 부문 간 거래가 들어간 조정 전 금액은 연결 외부매출과 다릅니다. 별도 5개사와 기준 보류 2개사도 참고용으로 남겼습니다.</p>
<p>기타는 분류표 30번이고 미분류는 배분 보류 금액입니다. 매출은 공시 수치이며 테마와 귀속은 추론입니다. 원표 재구성은 독립 검산과 구분합니다. 계산은 원 단위로 하고 화면은 억원 단위로 반올림합니다.</p>
<details><summary>실험 방법과 자회사 확인 내역</summary>
<p>1차 Luna 단일 105개, 복수 14개, 미판정 2개. 18개 항목의 분류나 탐색 범위를 사람이 정한 기준으로 보정한 후 최초 또는 검토 시점에 복수였던 14개사 18개 항목 모두 추가 탐색했습니다. 3개는 단일 재확인, 5개는 원표 재구성, 2개는 다른 표의 금액과 5% 미만 차이를 확인했습니다. 나머지는 미분리 6개, 기타만 분리 1개, 추정만 가능 1개입니다.</p>
<p>키움증권, LG씨엔에스, 아주스틸의 자체 분석 후보를 확인했습니다. 자회사 매출을 더하면 중복될 수 있어 모회사 표가 우선입니다. 예컨대 LG IT서비스는 LG씨엔에스의 클라우드와 AI가 묶여 있어 AI 비중을 별도로 정하지 않았습니다. 한국정보인증·한텍은 기존 하위 분석 자료에 없어 자체 결과를 적용하지 않았습니다.</p>
<p>지역·매출 유형으로 구분된 상위 항목도 포함합니다. 한경을 사용하지 않았으며 테마 정답률은 평가하지 않았습니다. 공시 번호와 표 번호는 별개입니다. T는 해당 XML 표의 순번, R과 C는 행과 열입니다.</p></details></article>
<h2>추가로 검토한 18개 항목</h2><article><table><thead><tr><th>기업</th><th>사업부</th><th>처리</th><th>배분 결과</th></tr></thead><tbody>"""
page+=''.join('<tr>'+''.join('<td>'+esc(str(x))+'</td>' for x in row)+'</tr>' for row in d['overview'])
page+='''</tbody></table></article><h2>기업별 결과</h2><p>기업명을 누르면 사업부와 근거 셀, DART 원문을 확인할 수 있습니다.</p>
<div class="ctrl"><input id="q" placeholder="기업명 · 종목코드 · 테마 검색"><select id="filter"><option value="">전체</option><option value="m">복수 테마 검토 기업</option><option value="u">미분류 금액 있음</option></select><button id="expand">기업 모두 펼치기</button><span id="count"></span></div>'''
page+=''.join(card for _,_,card in d['cards'])
page+='''</main><script>
const cards=Array.from(document.querySelectorAll('.card')),q=document.querySelector('#q'),f=document.querySelector('#filter'),b=document.querySelector('#expand')
function filter(){let n=0;for(const a of cards){a.hidden=!a.textContent.toLowerCase().includes(q.value.toLowerCase().trim())||!!(f.value&&a.dataset[f.value]!=='1');if(!a.hidden)n++}document.querySelector('#count').textContent=n+' / 50개사'}
q.oninput=f.onchange=filter;filter();b.onclick=()=>{let v=cards.some(a=>!a.hidden&&!a.open);cards.forEach(a=>{if(!a.hidden)a.open=v});b.textContent=v?'기업 모두 접기':'기업 모두 펼치기'}
</script></html>'''
(base/'index.html').write_text(page,encoding='utf8')
with zipfile.ZipFile(base/'report.zip','w',zipfile.ZIP_DEFLATED) as z:
    for k in ('index.html','companies.csv','segments.csv','allocation.csv','multi.csv','children.csv','routes.csv'):z.write(base/k,k)
