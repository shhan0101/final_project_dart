"""Render the snapshot as a standalone local review page."""
from contextlib import closing
from html import escape
import sqlite3
from build import OUT

STATUS = dict(BALANCED="합계 일치", GAP="합계 차이", MIXED="조정 혼합·보조금", AMBIGUOUS="음수·중복",
              EMPTY="매출 표 공란", OTHER_SCOPE="다른 구분·단위", NO_TABLE="사업부 표 없음",
              NO_BASE="분모 확인", NO_DATA="값 없음", MISSING="분기 없음")
ROLES = dict(segment="상위 후보", detail="하위", excluded="범위 제외", mixed="혼합", special="별도 항목", adjustment="조정")
CHECK = dict(EXACT="동일", NEAR="0.1% 이내", DIFFERENT="차이", UNPAIRED="미연결", INCOMPLETE="분기 누락")


def number(x):
    return f"{x:,}" if x is not None else "—"


def table(head, rows):
    return "<table><thead><tr>"+"".join(f"<th>{escape(h)}</th>" for h in head.split("|"))+"</tr></thead><tbody>"+"".join(
        "<tr>"+"".join(f"<td>{escape(str(x if x is not None else '—'))}</td>" for x in row)+"</tr>" for row in rows)+"</tbody></table>"


def report(db):
    page = ["""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>코스피 200 사업부 매출 검산</title>
<style>
body{margin:0;background:#f5f7fa;color:#152c42;font:15px/1.65 'Malgun Gothic',sans-serif}
main{max-width:1150px;margin:auto;padding:32px 4%}h1{font-size:30px;margin:4px 0}small,b{color:#00685f}
section,details{background:white;padding:14px 20px;border:1px solid #dbe3eb;border-radius:9px;margin:7px 0;overflow:auto}
section{display:flex;gap:5%;flex-wrap:wrap}strong{display:block;font-size:26px}summary{cursor:pointer}
summary span{display:inline-block;min-width:145px}summary b{display:inline-block;min-width:250px}
input,select{font:inherit;padding:7px;border:1px solid #b8c9d4;border-radius:5px}
nav{background:#f5f7fa;position:sticky;top:0;padding:14px 0}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:13px;font-variant-numeric:tabular-nums}
th,td{padding:6px 10px;text-align:right;border-bottom:1px solid #e4ebee}td:first-child,th:first-child{text-align:left}
th{background:#edf2f6}p{color:#475f71}a{color:#075f76}.warn{color:#975120}
</style><main><small>EPIC FINANCE　/　2026년 3분기</small><h1>코스피 200 사업부 매출 검산</h1>"""]
    companies = list(db.execute("""select c.code,c.workbook_name,coalesce(p.status,'MISSING'),p.segment_count,
      p.total_krw,p.segment_sum_krw,p.adjustment_krw,p.gap_krw,c.source_file,c.template from epic_company c
      left join epic_period p on p.code=c.code and p.sheet='FS-Q' and p.period='2026-09' order by c.code"""))
    page.append("<section>")
    for label, count in [("전체 기업",len(companies)),("부문 후보 있음",sum(bool(c[3]) for c in companies)),
                         ("합계 일치",sum(c[2]=="BALANCED" for c in companies)),
                         ("분기 없음",sum(c[2]=="MISSING" for c in companies))]:
        page.append(f"<div>{label}<strong>{count}개사</strong></div>")
    page.append("""</section><p>7~9월 상위 후보 합계에 조정액을 더하고 전사 매출을 뺀 값이 차이입니다. 허용 오차는 100만원과 전사 매출의 0.1% 중 작은 금액입니다. 합계 일치만으로 공시 보고부문과의 일치가 보장되지는 않습니다. 금액은 원 단위이며 빈 값은 —로 표시합니다.</p>
    <details><summary>공통 재무 항목과 실제 값이 있는 기업 수</summary>""")
    page.append(table("지표|엑셀 표기|전체 기간|2025년 연간|2026년 2분기|2026년 3분기", db.execute("""
        select metric,min(label),count(distinct code),count(distinct case when period='2025' then code end),
        count(distinct case when period='2026-06' then code end),count(distinct case when period='2026-09' then code end)
        from epic_facts where role='metric' group by metric order by 3 desc,1""")))
    page.append("""</details><nav><input id="search" placeholder="기업명 또는 종목코드"> <select id="state"><option value="">전체 검산 상태</option>""")
    for key, desc in STATUS.items():
        n=sum(c[2]==key for c in companies)
        if n:
            page.append(f'<option value="{key}">{desc} ({n})</option>')
    page.append('</select>　<span id="count"></span></nav>')
    for code,name,state,n,total,subtotal,adj,gap,path,template in companies:
        title=escape(code+"　"+name)
        color="" if state=="BALANCED" else "warn"
        page.append(f'<details data-key="{title}" data-status="{state}"><summary><b>{title}</b><span class="{color}">{STATUS[state]}</span><span>후보 {n or 0}개</span>차이 {number(gap)}</summary>')
        page.append(f'<p><a href="../../{escape(path)}">엑셀 원본 열기</a>　{escape(template)} 양식　전사 매출 {number(total)}　부문합 {number(subtotal)}　조정 {number(adj)}</p>')
        if state=="MISSING":
            page.append("<p>마지막 분기 열은 2026년 6월입니다. 9월 수치를 대체하지 않았습니다.</p>")
        else:
            facts=list(db.execute("""select label,section,role,cell,amount_krw,raw_value from epic_facts
              where code=? and period='2026-09' and role!='metric' order by row_no""",(code,)))
            if facts:
                page.append(table("에픽 항목|구분|처리|FS-Q 셀|7~9월 금액",
                          [(label,section,ROLES[role],cell,number(amt) if amt is not None else raw+" USD (배율 미확인)")
                           for label,section,role,cell,amt,raw in facts]))
        checks=list(db.execute("""select epic_label,epic_ytd_krw,dart_label,dart_krw,dart_basis,verdict,dart_cell,receipt
                                  from epic_dart_check where code=? order by seq""",(code,)))
        if checks:
            page.append("<h4>1~9월 누적 대조</h4><p>기존 DART 규칙 v3 후보와 비교했습니다. 같은 행의 세 분기 값이 모두 있어야 누적합니다. 공시 금액 대비 차이율이며 명칭 대응은 기존 규칙을 사용합니다.</p>")
            page.append(table("에픽|누적액|공시 후보|규칙 금액|기준|대조|원문 위치|접수번호",
                       [(a,number(b),c,number(d),e,CHECK[f],g,h) for a,b,c,d,e,f,g,h in checks]))
        page.append("</details>")
    page.append("""</main><script>
const q=document.querySelector('#search'),s=document.querySelector('#state');
function filterRows(){let n=0;for(const row of document.querySelectorAll('details[data-key]')){
row.hidden=!!((s.value&&s.value!==row.dataset.status)||!row.dataset.key.toLowerCase().includes(q.value.trim().toLowerCase()));
if(!row.hidden)n++}document.querySelector('#count').textContent=n+'개사'}
q.oninput=s.onchange=filterRows;filterRows()</script></html>""")
    (OUT/"index.html").write_text("".join(page),encoding="utf8")


if __name__=="__main__":
    with closing(sqlite3.connect((OUT/"epic200.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
        report(db)
