"""Rebuild the KOSPI 200 Epic snapshot offline. Never scan extra downloads."""
import csv
import hashlib
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "results/epic200"
METRICS = {
    "매출액":"sales", "영업수익":"operating_revenue", "보험손익":"insurance_result",
    "보험수익":"insurance_revenue", "영업이익":"operating_profit", "매출총이익":"gross_profit",
    "당기순이익":"net_income","연결 당기순이익":"consolidated_net_income",
    "당기순이익 - 지배주주":"owner_income","지배주주 당기순이익":"owner_income",
    "EBITDA":"ebitda","자산총계":"assets","부채총계":"liabilities","자본총계":"equity",
    "영업활동으로 인한 현금흐름":"operating_cash_flow",
    "투자활동으로 인한 현금흐름":"investing_cash_flow",
    "재무활동으로 인한 현금흐름":"financing_cash_flow",
    "순차입금":"net_debt","- CAPEX (유형자산 투자)":"capex",
    "PBR (배)":"pbr","PER (배)":"per","ROE (%)":"roe",
    "배당수익률 (%)":"dividend_yield","DPS (원, 보통주 기준)":"dps"
}
REGIONS = set("한국 대한민국 중국 미국 캐나다 일본 호주 베트남 유럽 아시아 미주 북미 중남미 인도네시아 태국 인도 러시아 국내 해외 남미 중동 아프리카 동남아 유럽지역".split())
ACTIVE = {"(사업부문별)", "(사업부별)", "(연결기준)", "(서비스별)", "(신분류기준)"}
UNIT = {"pbr":"multiple","per":"multiple","roe":"ratio","dividend_yield":"ratio","dps":"KRW/share"}
ADJUST = re.compile("연결조정|내부거래|조정|제거|중단|에누리")


def initial_section(labels: list[str]) -> str:
    top = []
    for label in labels:
        if label.startswith("("):
            break
        if label and not label.startswith("-") and not ADJUST.search(label) and label != "기타":
            top.append(label)
    if len(set(top)) >= 2 and set(top) <= REGIONS:
        return "지역 구분"
    gross = {x.replace("총매출액", "") for x in top if "총매출액" in x}
    net = {x.replace("순매출액", "") for x in top if "순매출액" in x}
    return "총액과 순액 혼재" if gross & net else "기본"


def lines(code, rows):
    names = [str(r[1] or "").strip() for r in rows]
    start = names.index("사업부별 매출액") if "사업부별 매출액" in names else -1
    stop = names.index("매출총이익", start) if start >= 0 else -1
    if names[8] == "매출액" and start < 0:
        raise ValueError(f"{code} 사업부 표 구조 변경")
    section = initial_section(names[start+1:stop]) if start >= 0 else "기본"
    active = section == "기본"
    parent = None
    for i, label in enumerate(names):
        if i < 8 or not label:
            continue
        if not start < i < stop:
            if label in METRICS:
                metric = METRICS[label]
                yield i+1, label, "전사", "metric", None, UNIT.get(metric,"KRW_million"), metric
            continue
        key = label.replace(" ", "")
        nested = label.startswith("(") and parent is not None and (
            key.startswith("(" + names[parent-1].replace(" ", "") + "-"))
        if label.startswith("(") and not nested:
            section, active, parent = label, key in ACTIVE, None
            continue
        unit = "USD_unspecified" if "USD" in section else "KRW_million"
        child = label.startswith("-") or nested
        if not active:
            role = "excluded"
        elif child:
            role = "detail"
        elif ADJUST.search(label):
            role = "mixed" if re.search("기타|지원", label) else "adjustment"
        elif re.search("^(합계|소계)$|보조금|AMPC", label):
            role = "special"
        else:
            role = "segment"
        yield i+1, label, section, role, parent if child else None, unit, None
        if not child:
            parent = i+1


def won(value):
    if type(value) not in (int, float):
        raise ValueError(f"비수치 금액 {value!r}")
    return int((Decimal(str(value))*1000000).to_integral_value(rounding=ROUND_HALF_UP))


def audit(template, total, entries, has_data):
    segments = [(name, value) for name, role, value in entries if role == "segment"]
    adjustments = [v for _, role, v in entries if role == "adjustment"]
    count = len(segments)
    subtotal = sum(v for _, v in segments) if count else None
    adj = sum(adjustments) if adjustments else None
    gap = subtotal + (adj or 0) - total if count and total is not None else None
    if not has_data:
        status = "NO_DATA"
    elif template != "매출액":
        status = "NO_TABLE"
    elif any(role in ("mixed", "special") for _, role, _ in entries):
        status, gap = "MIXED", None
    elif not count:
        status = "OTHER_SCOPE" if entries else "EMPTY"
    elif total is None or total <= 0 or subtotal <= 0:
        status = "NO_BASE"
    elif len({n for n, _ in segments}) != count or any(v < 0 for _, v in segments):
        status = "AMBIGUOUS"
    elif abs(gap) > min(1000000, total // 1000):
        status = "GAP"
    else:
        status = "BALANCED"
    return total, count, subtotal, adj, gap, status


def ingest(db, code, member, folder=ROOT / "results/epic_excel"):
    file = folder / (code+".xlsx")
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    with closing(load_workbook(file, read_only=True, data_only=True)) as book:
        if book["Cover"]["D9"].value != "A"+code:
            raise ValueError(f"{code} 표지 종목코드 불일치")
        company = book["Cover"]["D10"].value
        for sheet in ("FS-Q","FS-A"):
            rows = list(book[sheet].values)
            if rows[2][2] != company or "단위: 백만원" not in rows[6][1]:
                raise ValueError(f"{code} {sheet} 기업명 또는 단위 오류")
            template = rows[8][1]
            if sheet == "FS-Q":
                db.execute("INSERT INTO epic_company VALUES(?,?,?,?,?,?,?)",
                           (code, member, company, file.relative_to(ROOT).as_posix() if file.is_relative_to(ROOT) else str(file), digest, template, "1.1"))
            layout = list(lines(code, rows))
            db.executemany("INSERT INTO epic_line VALUES(?,?,?,?,?,?,?,?,?)",
                           [(code,sheet,*line) for line in layout])
            for col, date in enumerate(rows[6][3:], 3):
                if not isinstance(date, datetime) or date.month not in ((3,6,9,12) if sheet=="FS-Q" else (1,)):
                    raise ValueError(f"{code} {sheet} 기간 오류 {date}")
                period = date.strftime("%Y-%m" if sheet=="FS-Q" else "%Y")
                key = (code,sheet,period)
                values, entries = [], []
                total = None
                for row, name, section, role, parent, unit, metric in layout:
                    raw = rows[row-1][col]
                    if raw is None:
                        continue
                    amount = won(raw) if unit == "KRW_million" else None
                    values.append((*key,row,str(raw),amount))
                    if metric == "sales":
                        total = amount
                    if role != "metric":
                        entries.append((name,role,amount))
                result = audit(template,total,entries,bool(values))
                db.execute("INSERT INTO epic_period VALUES(?,?,?,?,?,?,?,?,?,?)",
                           (*key,get_column_letter(col+1),*result))
                db.executemany("INSERT INTO epic_value VALUES(?,?,?,?,?,?)",values)


def compare(db):
    """Compare Jan-Sep flows only when the same source line has all three quarters."""
    with (ROOT/"results/2026Q3/rule_v3/matches.csv").open(encoding="utf-8-sig") as f:
        reference = list(csv.DictReader(f))
    for code, in db.execute("SELECT code FROM epic_company"):
        expected = [r for r in reference if r["종목코드"] == code]
        counts = Counter(r["에픽명"] for r in expected)
        actual = list(db.execute("""
            SELECT label,row_no,count(*),sum(amount_krw) FROM epic_segments
            WHERE code=? AND sheet='FS-Q' AND period IN ('2026-03','2026-06','2026-09')
            GROUP BY label,row_no ORDER BY row_no""", (code,)))
        used = set()
        pairs = []
        for name, row, n, value in actual:
            ref = None
            if counts[name] == 1 and sum(a[0]==name for a in actual)==1:
                ref = next(r for r in expected if r["에픽명"]==name)
                used.add(name)
            pairs.append((name,row,n,value if n==3 else None,ref))
        pairs.extend((None,None,0,None,r) for r in expected if r["에픽명"] not in used)
        for seq, (name,row,n,value,ref) in enumerate(pairs,1):
            r = ref or {}
            dart = int(r["규칙원"]) if ref and r["규칙원"] else None
            delta = value-dart if value is not None and dart is not None else None
            if delta is None:
                verdict = "INCOMPLETE" if row and n<3 else "UNPAIRED"
            elif delta == 0:
                verdict = "EXACT"
            elif abs(delta)*1000 <= abs(dart):
                verdict = "NEAR"
            else:
                verdict = "DIFFERENT"
            db.execute("INSERT INTO epic_dart_check VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (code,"2026-09",seq,name,row,n,value,r.get("접수번호"),r.get("공시명"),
                        r.get("원문위치"),r.get("기준"),dart,delta,verdict,r.get("상태"),r.get("연결근거")))


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    with (ROOT/"kospi200/members.csv").open(encoding="utf-8-sig") as f:
        members = list(csv.DictReader(f))
    if len(members) != 200 or len({r["code"] for r in members}) != 200:
        raise ValueError("코스피 200 종목 목록 확인 필요")
    with TemporaryDirectory(dir=OUT) as tmp:
        target = Path(tmp)/"epic200.sqlite"
        with closing(sqlite3.connect(target)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript((HERE/"schema.sql").read_text(encoding="utf8"))
            with db:
                for row in members:
                    ingest(db,row["code"],row["name"])
                compare(db)
            if db.execute("PRAGMA integrity_check").fetchone()!=("ok",) or db.execute("PRAGMA foreign_key_check").fetchone():
                raise ValueError("DB integrity failure")
            print(db.execute("select status,count(*) from epic_period where period='2026-09' group by status").fetchall())
        target.replace(OUT/target.name)


if __name__ == "__main__":
    build()
