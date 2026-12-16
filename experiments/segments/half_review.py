from code765 import root,sys
from html import escape as e
import csv
w=root/sys.argv[1]
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
before={d['코드']:d for d in rows(root/sys.argv[2]/'companies.csv')}
cards=[];counts={}
for d in rows(w/'segment_audit.csv'):
    c=d['코드'];old=before[c]
    origin=old['미확정사유'] if old['합계판정']=='미확정' else ''
    cats=['전체']
    if origin in ('구성 항목 미확정','누적 기준 미확보'):cats.append('기존 미확정 37개사')
    if d['검토']:cats.append('단일·집중 검토')
    if '실질 1행' in d['검토']:cats.append('한경 복수·실질 1행')
    if d['합계']!='합계 일치':cats.append(d['합계'])
    elif d['행비교']=='행 금액 일치':cats.append('행 금액 일치')
    for k in cats:counts[k]=counts.get(k,0)+1
    def names(k):return '<br>'.join(e(n) for n in d[k].split(' | ')) or '—'
    url=f'<a target="_blank" rel="noopener" href="{e(d["원문"])}">DART 원문 ↗</a>' if d['원문'] else ''
    tag=e(d['검토'] or d['미확정'] or d['행비교'])
    cards.append(f"""<details data-g="{e('|'.join(cats))}"><summary><b>{e(d['기업'])} <small>{c}</small></b><span>{d['분류']}</span><span>{d['합계']}</span><span>{d['추출행']} / {d['한경행']}</span><span>{d['상위명수'] or '—'} / {d['한경조정제외명수'] or '—'}</span><em>{tag}</em></summary>
    <article>{url}　{d['공시표']}　이전 판정 {origin or old['합계판정']}　·　{d['행비교']}<section><div><h3>공시 금액 행</h3>{names('공시표시명')}</div><div><h3>공시 상위 사업부명</h3>{names('부문')}</div><div><h3>한경 원문 항목</h3>{names('한경')}</div></section></article></details>""")
opts=''.join(f'<option value="{e(k)}">{e(k)} ({counts[k]})</option>' for k in sorted(counts,key=lambda k:k!='전체'))
html="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>반기 사업부 검토</title>
<style>body{margin:0;background:#f1f5f7;color:#14354a;font:15px/1.65 system-ui}header,nav,main{padding:18px 4vw}header{background:#103449;color:white}header a{color:#94eedb}h1{margin:4px 0}nav{background:white;position:sticky;top:0}select,input{padding:10px;border:1px solid #b4c8d2;border-radius:7px;margin-right:10px}summary,.head,section{display:grid;grid-template-columns:1.5fr 1fr .9fr .75fr .8fr 1.65fr;gap:12px;padding:14px;cursor:pointer}section{grid-template-columns:repeat(3,1fr);overflow-wrap:anywhere}details{background:white;border:1px solid #dde6eb;border-radius:8px;margin-bottom:6px}em{color:#965413;font-style:normal}small{color:#648499}article{padding:16px;background:#f6fbfb}a{color:#007568}@media(max-width:780px){summary,.head,section{grid-template-columns:1fr 1fr}}</style>
<header>2026년 1~6월 · DART × 한경 FS-Q<h1>사업부 구성 검토</h1>공시 / 한경 순서로 표시합니다. 원문 행에는 품목·판매구분·연결조정이 포함됩니다. 상위명은 공시의 모든 비조정 행에서 사업부명이 확인될 때만 세며, 한경은 조정 제외 항목명을 셉니다. 같은 이름은 공백을 없애고 한 번만 셉니다.<br>실질 1행은 조정과 0원을 제외한 금액 행이 하나인 경우입니다. 합계 근접은 단일 행과 추출 합계의 차이가 0.1% 이내인 경우입니다. 검토 표시는 오류 확정을 뜻하지 않습니다.<p><a href="index.html">금액 비교</a>　<a href="paths/index.html">품목·매출유형</a>　<a href="segment_audit.csv">비교 CSV</a></p></header>
<nav><input placeholder="기업명·코드·항목"><select>"""+opts+"""</select><output></output></nav><main><div class=head><b>기업</b><b>분류</b><b>합계 판정</b><b>원문 행</b><b>상위명</b><b>검토 사유 / 행 비교</b></div>"""+''.join(cards)+"""</main>
<script>const q=document.querySelector('input'),s=document.querySelector('select'),ds=Array.from(document.querySelectorAll('details'),d=>[d,d.textContent.toLowerCase(),d.dataset.g.split('|')]);function update(){let n=0;for(const [d,t,g] of ds){d.hidden=!g.includes(s.value)||!t.includes(q.value.toLowerCase());if(!d.hidden)n++}document.querySelector('output').textContent=n+'개사'}q.oninput=s.onchange=update;update()</script></html>"""
assert len(cards)==765
(w/'review.html').write_text(html,encoding='utf8')
