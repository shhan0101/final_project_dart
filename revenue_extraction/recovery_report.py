"""Static audit view and downstream theme input from the same immutable decisions."""
import csv
from collections import Counter
from html import escape
from batch33_start import read


def report(frozen):
    data=read(frozen)
    rs=data['results']
    out=frozen.parent/frozen.stem
    out.mkdir(exist_ok=True)
    cost=sum(x['cost'] for x in rs)/1e9
    counts=Counter(x['status'] for x in rs)
    html="""<!doctype html><html lang="ko"><meta charset=utf-8><title>3차 복구 결과</title>
<style>body{margin:30px auto;font:15px/1.6 system-ui;color:#163450;background:#f2f5f9;max-width:1150px;padding:12px}
header,details{background:white;padding:16px 22px;border-radius:12px;margin:10px 0}header{background:#122e46;color:white}
a{color:#9ce3dc}summary{font-size:17px;cursor:pointer}strong{color:#07685f}small{color:#556779}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td,th{text-align:right;padding:6px;border-bottom:1px solid #d9e1eb}
td:first-child,th:first-child{text-align:left}th{background:#e6f2f4}div{overflow:auto}p{margin:8px 0}</style>
<header>2026년 1~9월　/　DART　/　기존 전사 검토 대상<h1>3차 복구 결과</h1>"""
    html+='　·　'.join(f'{s} {n}개사' for s,n in counts.items())
    html+=f'<p>신규 응답 {sum(bool(x.get("decision")) for x in rs)}건　·　추정 비용 USD {cost:.9f}</p>'
    html+='<a href="theme.csv">테마 입력 CSV</a>　<a href="audit.csv">검산·비용 CSV</a></header>'
    html+='<p>금액 단위는 원입니다. 비중은 조정 전 항목 합계 기준이며 연결조정은 검산에만 반영합니다. 전사 미분류 100%는 테마를 배정하지 않은 잔액입니다.</p>'
    with (out/'theme.csv').open('w',encoding='utf-8-sig',newline='') as stream, (out/'audit.csv').open('w',encoding='utf-8-sig',newline='') as audit:
        w=csv.writer(stream)
        a=csv.writer(audit)
        w.writerow(['종목코드','기업','상태','항목','종류','원액','조정 전 비중 %','전사매출','근거표','금액셀','명칭셀','접수번호'])
        a.writerow(['코드','기업','기존 상태','3차 상태','XBRL 원','표','선택 합계셀','원표 차이 원','재확인 셀','항목합','조정액','조정 후 차이','추정 USD','원응답','설명'])
        for x in sorted(rs,key=lambda x:(not x.get('parts'),x['company'])):
            name=escape(x['company'])
            base=x.get('base')
            adj=x.get('elimination')
            gap=x.get('gap')
            d=x.get('table_gap')
            reason=x['why']
            a.writerow([x['code'],x['company'],'검토',x['status'],x['total'],x['table'],x.get('total_cell'),d,x.get('retry'),
                        base if gap is not None else None,adj,gap,x['cost']/1e9,x.get('decision'),reason])
            html+=f'<details{" open" if gap is not None else ""}><summary><b>{name}</b>　<small>{x["code"]} · {x["scope"]}</small>　검토 → <strong>{x["status"]}</strong>　{ x["total"]:,}원</summary>'
            html+=f'<p>접수번호 {x["receipt"]}　·　선택표 {escape(x["table"])}　{escape(x.get("total_cell",""))}'
            if d is not None:html+=f'　·　표 합계와 XBRL 차이 {d:+,}원'
            if x.get('retry'):html+=f'　·　전사 태그 재확인 {x["retry"]} (차이 0원)'
            html+='</p><div><table><tr><th>항목</th><th>종류</th><th>매출액</th><th>비중</th><th>근거</th></tr>'
            for p in x['theme']:
                w.writerow([x['code'],x['company'],x['status'],p['name'],p['kind'],p['krw'],p['weight']*100,
                            x['total'],p['table'],p['cell'],p['label'],x['receipt']])
                html+=f'<tr><td>{escape(p["name"])}</td><td>{p["kind"]}</td><td>{p["krw"]:,}</td><td>{p["weight"]:.3%}</td><td>{p["table"]} {p["cell"]}</td></tr>'
            if x['theme']:
                html+=f'<tr><th>비중 산출 합계</th><th></th><th>{base:,}</th><th>{sum(p["weight"] for p in x["theme"]):.2%}</th><th></th></tr>'
            for p in x.get('parts',[]):
                if p['adjustment']:html+=f'<tr><td>{escape(p["name"])}</td><td>조정</td><td>{p["krw"]:,}</td><td>—</td><td>{p["table"]} {p["value"]}</td></tr>'
            html+='</table></div>'
            if gap is not None:html+=f'<p>조정 후 {base+adj:,}원　·　XBRL {x["total"]:,}원　·　차이 {gap:+,}원</p>'
            if reason:html+=f'<small>원응답 및 검산 메모　{escape(reason)}</small>'
            html+='</details>'
    page=out/'index.html'
    page.write_text(html+'</html>',encoding='utf-8')
    return page
