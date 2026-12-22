"""Offline evidence audit of the 2026Q3 exception snapshot. Does not alter source DB."""
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal
from itertools import combinations
import hashlib
import re
import sqlite3
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from hierarchy import c
from reconcile import OUT, ROOT, read
from build import won

FOLDER=OUT/"2026Q3"
HEAD="CFY2026dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember"


def partition(rows: list) -> str:
    # Only screen for a disjoint numeric cover, never assign labels by value.
    a=[(i,t["dart_krw"]) for i,t in enumerate(rows) if t["dart_label"] and t["dart_krw"]!=0]
    b=[(i,t["epic_krw"]) for i,t in enumerate(rows) if t["epic_label"] and t["epic_krw"]!=0]
    if any(t[1] is None for t in a+b):
        return "분기 부족"
    if not a and not b:
        return "0원만 남음"
    if not a or not b:
        return "한쪽만 존재"

    def cover(left: list,right: list,limit: int) -> bool:
        if not left or not right:
            return not left and not right
        for n in range(1,min(limit,len(left))+1):
            for m in range(1,(min(limit,len(right)) if n==1 else 1)+1):
                for sub in combinations(left[1:],n-1):
                    x=(left[0],)+sub
                    s=sum(t[1] for t in x)
                    for y in combinations(right,m):
                        if abs(s-sum(t[1] for t in y))*1000>abs(s):
                            continue
                        if cover([t for t in left if t not in x],[t for t in right if t not in y],limit):
                            return True
        return False

    if abs(sum(v for _,v in a)-sum(v for _,v in b))*1000>sum(abs(v) for _,v in a):
        return "범위 확인"
    if len(a)==len(b) and cover(a,b,1):
        return "1대1"
    return "묶음" if cover(a,b,4) else "범위 확인"


def source(db: sqlite3.Connection,r: sqlite3.Row,digest: str,quarterly: list) -> tuple:
    receipt=r["receipt"]
    path=ROOT.parents[1]/'data/legacy_input'/receipt/(receipt+".xml")
    data=path.read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest
    xml=data.decode("utf-8-sig")
    positions=[m.start() for m in re.finditer("<TABLE ",xml)]
    lo=xml.index('AASSOCNOTE="D-0-3-2-0"')
    hi=xml.index('AASSOCNOTE="D-0-3-3-0"')
    def table(i: int) -> c.Table:
        p=positions[i-1]
        return c.table(i,xml[p:xml.index("</TABLE>",p)],xml[p-1200:p])
    found=[]
    for i,p in enumerate(positions,1):
        if not lo<p<hi:
            continue
        t=table(i)
        for loc,attrs in t.attrs.items():
            if attrs.get("ACODE")=="ifrs-full_Revenue" and attrs.get("ACONTEXT")==HEAD:
                found.append((f"T{i}:{loc}",int(c.amount(t.cells[loc]).scaleb(-int(attrs["ADECIMAL"])))))
    assert len(set(v for _,v in found))==1
    cell,main=found[0]
    rows=[]
    for z in db.execute("SELECT * FROM comparison WHERE code=? AND verdict='DIFFERENT'",(r["code"],)):
        num,refs=z["dart_cell"].split(":",1)
        t=table(int(num[1:]))
        keys=[]
        for ref in refs.split("+"):
            if ref.startswith("grid"):
                y,x=map(int,ref[4:].split(":"))
                ref=t.grid[y-1][x-1]
            keys.append(ref)
        def value(key: str) -> int:
            return int(c.amount(t.cells[key])*t.scale)
        raw=sum(value(k) for k in keys)
        assert raw==z["original_krw"] and t.scale>0
        location=num+":"+"+".join(keys)
        if raw!=z["dart_krw"]:
            # Audit-only cell references, not rules for future periods.
            adjustment={"T700:R7C17":"R7C18","T221:R6C4":"R6C8"}[location]
            assert raw+value(adjustment)==z["dart_krw"]
            location+="+"+adjustment
        y=z["epic_row"]
        assert quarterly[y-1][1].strip()==z["epic_label"]
        cols=[i for i,d in enumerate(quarterly[6]) if hasattr(d,"year") and d.year==2026 and d.month in (3,6,9)]
        assert len(cols)==3
        total=sum(won(quarterly[y-1][j]) for j in cols)
        assert total==z["epic_krw"]
        rows.append(f"| {z['dart_label']} | {location} | {z['dart_krw']:,} | {z['epic_label']} | {get_column_letter(cols[0]+1)}{y}~{get_column_letter(cols[-1]+1)}{y} | {total:,} | {total-z['dart_krw']:+,} |")
    assert quarterly[8][1]=="매출액"
    ep=sum(won(quarterly[8][j]) for j in cols)
    return main,ep,cell,rows


def run() -> None:
    summaries={r["종목코드"]:r for r in read(ROOT/"results/2026Q3/rule_v3/summary.csv")}
    hashes={r["receipt"]:r["sha256"] for r in read(ROOT/"results/2026Q3/reports.csv")}
    groups=defaultdict(list)
    titles={"partial":"부분 미매칭","scope":"분류·명칭 미대응","source":"에픽 자료와 범위","missing":"기타 분기 부족"}
    details=[]
    counts=Counter()
    with closing(sqlite3.connect((FOLDER/"reconcile.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        for r in db.execute("""SELECT * FROM review JOIN agent_result USING(code) JOIN epic_company USING(code)
                     WHERE all_close=0 AND status!='제안 전행 근접' ORDER BY code"""):
            code=r["code"]
            title=r["workbook_name"]
            file=ROOT/r["source_file"]
            assert hashlib.sha256(file.read_bytes()).hexdigest()==r["sha256"]
            with closing(load_workbook(file,read_only=True,data_only=True)) as wb:
                assert wb["Cover"]["D9"].value=="A"+code
                q=list(wb["FS-Q"].values)
            if r["different"]:
                main,ep,loc,rows=source(db,r,hashes[r["receipt"]],q)
                assert main==int(summaries[code]["연결원"])
                counts["차이 행"]+=len(rows)
                counts["전사 0.1% 초과"]+=int(abs(ep-main)*1000>abs(main))
                n=r["receipt"]
                details.extend([f"### {title} {code}",f"[XML 원문](../../../../../data/legacy_input/{n}/{n}.xml) · [엑셀](../../epic_excel/{code}.xlsx) · 접수번호 {n}",
                    f"연결 손익계산서 {loc} 누적 매출 {main:,}원. 에픽 전사 분기합 {ep:,}원. 차이 {ep-main:+,}원.",
                    "","| 공시 구분 | XML 위치 | 코드 재현액 | 에픽 구분 | FS-Q | 에픽 누적 | 에픽 − 코드 |",
                    "|---|---|---:|---|---|---:|---:|",*rows,""])
                continue
            if r["route"]=="SOURCE":
                sections=list(db.execute("select distinct section from epic_line where code=? and sheet='FS-Q' and role!='metric'",(code,)))
                note={"MISSING":"9월 열 없음","OTHER_SCOPE":" / ".join(t[0] for t in sections),"EMPTY":"부문값 공란"}[r["period_status"]]
                groups["source"].append(f"| {title} | {q[6][-1]:%Y-%m} | {q[8][1]} | {note} |")
                continue
            g="partial" if r["compared"] else "scope" if r["route"]=="SCOPE" else "missing"
            items=list(db.execute("select * from comparison where code=? and verdict='UNPAIRED'",(code,)))
            def labels(field: str) -> str:
                return " / ".join(z[field] for z in items if z[field]) or "—"
            a,b=labels("dart_label"),labels("epic_label")
            counts[g+" 옛 이름"]+=int(bool(re.search(r"\(\s*(구[\s:：.]|舊|구명칭)",a+b)))
            mode=partition(items)
            counts[g+" "+mode]+=1
            groups[g].append(f"| {title} | {mode} | {a} | {b} |")
    assert len(groups["partial"])==21 and len(groups["scope"])==37 and len(groups["source"])==35
    assert counts["차이 행"]==40 and counts["전사 0.1% 초과"]==2
    intro="""# 코스피 200 미통과 120개사 원본 대조

2026년 1~9월 누적 기준이다. **[26개사별 판정과 근거 표](../../../epic200/audit_2026q3.md)**를 먼저 본다.
코드 전행 근접 66개사와 AI 전행 근접 후보 14개사는 제외했다. 후자는 확정 결과가 아니다.

## 금액 차이 26개사

금액 단위는 원이다. 원본 XML의 연결 당기 누적 매출과 코드의 전사 기준액은 26개사 모두 일치한다. 에픽 전사 분기합이 공시 누적과 0.1% 넘게 다른 회사는 코오롱인더와 한화시스템이다.
40개 차이 행 모두 코드 금액을 공시 셀에서, 에픽 금액을 엑셀에서 재현했다. 표 선택과 분류의 타당성은 별도 판단이 필요하다.
T는 XML의 표 순번, R과 C는 병합 확장 전 실제 행과 셀 순번이다. + 기호는 원문 부호대로 합산한다.
"""
    lines=[intro,*details]
    for key,title in titles.items():
        lines.extend([f"## {title} {len(groups[key])}개사",""])
        if key=="source":
            lines+=["| 기업 | 마지막 열 | 첫 지표 | 비교 제한 |","|---|---|---|---|"]
        else:
            lines+=["미대응 금액만 대상으로 공시 금액 대비 0.1% 이내에서 1대1 또는 최대 4대1·1대4로 중복 없이 모두 대응하는지 검사했다. 명시적 0원은 이 진단에서만 제외했다. 공란은 0으로 바꾸지 않았다. 합이 같아도 같은 사업이라는 뜻은 아니다.","","| 기업 | 숫자 후보 | 남은 공시 항목 | 남은 에픽 항목 |","|---|---|---|---|"]
        lines.extend(groups[key]+[""])
    (FOLDER/"source_audit.md").write_text("\n".join(lines),encoding="utf8")
    print(counts)


if __name__=="__main__":
    run()
