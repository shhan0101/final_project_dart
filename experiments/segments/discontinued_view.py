"""Create a standalone audit view from the hash-checked offline result."""
from discontinued_scan import BASE,sha,json,write_once
from html import escape
import sys

def amount(v):
    return '—' if v is None else format(v,',')

def view(r):
    details=[]
    for c in r['candidates']:
        desc=escape(c.get('labels',''))
        if c.get('anchor'):desc+=f" · 주석 손익 {c['anchor']} ↔ 손익계산서 {c['profit']}"
        details.append(f"<p><b>{c['table']}:{c['cell']}</b> {escape(c.get('role','주석 매출'))} {escape(c['raw'])} {c['unit']}　{desc}</p>")
    for h in r['differences']:
        details.append(f"<p>비교 후보 {h['table']}　차이 {amount(h['gap'])}　{h['diagnosis']}</p>")
    details.extend('<blockquote>'+escape(n['text'])+'</blockquote>' for n in r['notes'][:5])
    if r['receipt']:details.append(f'<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={r["receipt"]}">DART {r["receipt"]}</a>')
    info=escape(r['issue'] or r['action'])
    unit=r['currency'] if r.get('currency') in ('USD','CNY') else '원'
    return f"""<tbody data-role="{r['route']}" data-gap="{int(bool(r['differences']))}"><tr><td>{r['stock']}</td><td><button aria-expanded="false">{escape(r['name'])}</button></td><td>{r['scope']}</td><td>{r['route']}</td><td>{amount(r['signed']) if r['confirmed'] else '—'}</td><td>{amount(r['profit'])}</td><td>{amount(r['gap'])}</td><td>{info}</td></tr>
    <tr hidden><td colspan="8"><section>전사 {amount(r['total'])} {unit}　부문표 {r['selected'] or '—'}　{r['action']}　중단손익 근거 {r['profit_ref'] or '—'}{''.join(details)}</section></td></tr></tbody>"""

def render(path):
    b=path.read_bytes()
    assert path.stem=='result-'+sha(b)
    data=json.loads(b)
    rows=data['rows']
    order=['주석 XML','매출 태그','검토','손익 0','근거 미확인','기간 제외']
    page="""<!DOCTYPE html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ETF 편입기업 중단영업 검산</title>
    <style>body{margin:3% auto;width:94%;max-width:1420px;font:15px/1.6 "Malgun Gothic",sans-serif;color:#173249}h1{margin:0;font-size:27px}small{color:#057869;font-weight:bold}p{margin:6px 0}nav{margin:24px 0 12px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}input,select{padding:9px;border:1px solid #a2baca;border-radius:5px}main{overflow:auto;max-height:72vh}table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums}td,th{padding:9px;text-align:left;border-bottom:1px solid #dce4e8}th{background:#183852;color:white;position:sticky;top:0}td:nth-child(n+5):nth-child(-n+7){text-align:right}tbody[data-role="검토"] td:nth-child(4){color:#a55914}button,a{color:#056e6b;font:inherit;font-weight:bold;border:0;background:none;cursor:pointer;padding:0}section{background:#f1f7fa;padding:15px;white-space:normal;max-width:1080px}blockquote{margin:10px 0;padding-left:12px;border-left:3px solid #7bb1bb}tr:hover{background:#f5f8f9}</style>
    <small>DART　2026년 1~9월 누적</small><h1>ETF 편입기업 중단영업 검산</h1>
    <p>기업명을 누르면 공시 근거와 검토 후보가 열립니다. 금액은 기업별 공시 통화로 표시합니다.</p>
    <p>검산 차이는 채택한 부문 합계에 공시 조정을 반영한 뒤 전사 매출을 뺀 값입니다. 중단영업 매출은 별도 표시하며 다시 차감하지 않습니다.</p>
    <p>0은 공시의 0 또는 대시 표기입니다. —는 미확정 또는 비교 불가입니다. 근거 미확인은 중단영업이 없다는 판정이 아닙니다.</p>
    <nav><input placeholder="기업명 또는 종목코드" id="q"><select id="role"><option value="">전체 기업</option>"""
    page+=''.join(f'<option value="{k}">{k} ({sum(r["route"]==k for r in rows)})</option>' for k in order)
    page+='</select><label><input type="checkbox" id="diff"> 다른 후보표에 차이가 있는 기업만</label><b id="count"></b></nav><main><table><thead><tr>'+''.join(f'<th>{s}</th>' for s in ['종목코드','기업','범위','처리','중단영업 매출','중단영업 손익','검산 차이','판단 근거'])+'</tr></thead>'
    page+=''.join(view(r) for r in sorted(rows,key=lambda r:(order.index(r['route']),r['name'])))
    page+="""</table></main><script>
    const items=[...document.querySelectorAll('tbody')],q=document.querySelector('#q'),sel=document.querySelector('#role'),diff=document.querySelector('#diff');
    function apply(){let n=0;for(const el of items){el.hidden=(sel.value&&el.dataset.role!==sel.value)||(diff.checked&&el.dataset.gap!=='1')||!el.rows[0].textContent.toLowerCase().includes(q.value.trim().toLowerCase());if(!el.hidden)n++}document.querySelector('#count').textContent=n+'개사'}
    for(const el of items){let btn=el.querySelector('button');btn.onclick=()=>{el.rows[1].hidden=!el.rows[1].hidden;btn.setAttribute('aria-expanded',!el.rows[1].hidden)}}
    document.querySelector('nav').oninput=apply;apply()</script></html>"""
    print(write_once(BASE/('review-'+sha(page.encode())[:12]+'.html'),page.encode()))
if __name__=='__main__':render(BASE/sys.argv[1])
