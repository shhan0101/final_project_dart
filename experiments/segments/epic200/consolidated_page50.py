from consolidated_score50 import OUT,readcsv,load
from html import escape as h
from collections import defaultdict
def won(v):return f'{int(v):,}' if v else '—'
def page():
    cov=readcsv(OUT/'coverage.csv');facts=readcsv(OUT/'segments.csv');comp=readcsv(OUT/'comparison.csv')
    stats=load(OUT/'summary.json');rows=[]
    ref=defaultdict(list)
    for r in readcsv(OUT.parent/'parent_only'/'comparison.csv'):
        if r['에픽 사업부']:ref[r['종목코드']].append((r['에픽 사업부'],r['에픽 매출(원)']))
    for a,b in zip(cov,comp):
        code=a['code'];assert code==b['code']
        seg=[x for x in facts if x['code']==code]
        left=''.join(f"<tr><td>{r['role']} · {h(r['label'])}<small>{h(r['cells'])}</small></td><td>{won(r['amount_krw'])}</td></tr>" for r in seg)
        right=''.join(f'<tr><td>{h(l)}</td><td>{won(v)}</td></tr>' for l,v in ref[code])
        rows.append(f"""<details data-status="{a['consolidated_status']}" data-label="{b['current_status']}" data-name="{h(a['company'])} {code}">
<summary><strong>{h(a['company'])}<small>{code}</small></strong><span>{a['standalone_status']}</span><b>{a['consolidated_status']}</b>
<span>{a['division_count']}개</span><span>{a['basis'] or '—'}</span><span>{b['current_status']}</span></summary>
<section><a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={a['receipt']}" target="_blank" rel="noopener">DART 원본 ↗</a>
<p>손익계산서 {a['source']}　{('부문표 T'+a['division_table']) if seg else ''}　{('검산 차이 '+won(a['delta_krw'])+'원') if seg else ''}</p>
<div class="pair"><div><h3>연결 매출　{won(a['revenue_krw'])}원</h3><table>{left}</table></div>
<div><h3>한경 매출　{won(b['epic_total'])}원</h3><table>{right}</table></div></div>
<p>{h(a['evidence'])}</p></section></details>""")
    html="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>연결 사업부 매출 검산</title>
<style>body{margin:4% auto;width:94%;max-width:1180px;font:15px/1.55 system-ui;color:#192f44;background:#f3f6f7}h1{letter-spacing:-1px}header,details{background:white;border:1px solid #dfe6ea;border-radius:10px;margin:6px 0}header{padding:20px}small{display:block;color:#617284;font-size:12px;overflow-wrap:anywhere}summary,.top{display:grid;grid-template-columns:1.4fr 1fr 1fr .55fr 1fr 1.1fr;align-items:center;padding:12px;cursor:pointer}b,a{color:#00695f}section{padding:18px;background:#f8fafb}.pair{display:grid;grid-template-columns:1fr 1fr;gap:28px}table{width:100%;font-size:14px; font-variant-numeric:tabular-nums}td{padding:6px;border-bottom:1px solid #dae4ea}td+td{text-align:right}input,select{padding:10px;margin:14px 5px 5px 0;border:1px solid #bdcbd3;border-radius:5px}.top{font-size:13px;color:#486172}@media(max-width:760px){.pair{display:block}summary,.top{grid-template-columns:repeat(3,1fr);gap:8px;font-size:12px}}</style>
<header><small>2026년 1~9월 누적　 /　코스피 200 고정 표본 50개사</small><h1>연결 기준 사업부 매출 검산</h1>
<b>연결 주석 31개사　·　본문 4개사　·　단일부문 11개사　·　제외 4개사</b>
<p>공시 표를 직접 검토해 선정한 결과입니다. 사업부 122행 중 조정 전 금액은 해당 회사의 조정행과 함께 보세요. 조정액을 사업부에 임의로 배분하지 않았습니다.</p>
<small>기업을 펼치면 두 자료가 각각 원래 순서로 표시됩니다. 좌우 행 순서는 대응 관계가 아닙니다. 한경 비교는 명칭 대응 후 금액 오차 0.1% 기준입니다. 모든 금액은 원 단위입니다.</small></header>
<input id=q placeholder="기업명 또는 종목코드"><select id=s><option value="">연결 결과 전체</option><option>연결주석</option><option>본문</option><option>단일부문</option><option>법인명 기준 제외</option><option>품목표만 확인</option></select>
<select id=l><option value="">한경 비교 전체</option><option>전 행 일치</option><option>금액 차이 포함</option><option>분류·명칭 차이</option><option>비교 보류</option></select> <b id=count>50개사</b>
<div class=top><span>기업</span><span>기존 별도</span><span>연결 결과</span><span>부문</span><span>합산 방법</span><span>한경 비교</span></div>"""
    assert len(rows)==50 and len(facts)>120
    (OUT/'index.html').write_text(html+''.join(rows)+"""<script>function filter(){let n=0;for(let d of document.querySelectorAll('details')){d.hidden=!d.dataset.name.toLowerCase().includes(q.value.trim().toLowerCase())||!!s.value&&s.value!=d.dataset.status||!!l.value&&l.value!=d.dataset.label;if(!d.hidden)n++}count.textContent=n+'개사'}document.oninput=filter</script></html>""",encoding='utf8')
if __name__=='__main__':page()
