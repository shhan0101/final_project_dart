"""Offline reconciliation. Original DART values and the V3 baseline stay intact."""
import argparse
import csv
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from build import ROOT, HERE, OUT, ingest


def read(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def key(label: str) -> str:
    s = unicodedata.normalize("NFKC", label).casefold()
    s = re.sub(r"\s+|\(주\)|\(\*\d*\)|,\s*보고부문$", "", s)
    s = re.sub(r"\((구[:.]?|舊)[^()]+\)$", "", s)
    return re.sub(r"(사업부문|사업부|부문|사업|분야)(?=등$|$)", "", s)


def similarity(dart: str, epic: str) -> str:
    if not dart or not epic:
        return ""
    if dart == epic:
        return "literal"
    a, b = key(dart), key(epic)
    if a == b and a:
        return "normalized"
    for left, right in [(a,b),(b,a)]:
        if re.fullmatch(r"[a-z][a-z0-9]{2,}", left) and (
            right.endswith("("+left+")") or right.startswith(left+"(")):
            return "acronym"
        if len(left) >= 3 and right.endswith(")") and key(right.split("(")[0]) == left:
            return "qualified"
        if len(left) >= 4 and right == left + "업":
            return "industry"
    return ""


def links(refs: list[dict], labels: list[str]) -> dict:
    """Keep traceable previous links; never force a choice between competing labels."""
    result = {}
    for mode in ("prior","general"):
        options = {}
        for i, row in enumerate(refs):
            if i in result or row.get("연결근거") == "범위 검토":
                continue
            choices = []
            for j,label in enumerate(labels):
                if any(j == v[0] for v in result.values()):
                    continue
                if mode == "prior":
                    why = "v3:"+row["연결근거"] if row.get("에픽명") == label else ""
                else:
                    why = similarity(row["공시명"],label)
                if why:
                    choices.append((j,why))
            options[i] = choices
        counts = Counter(j for items in options.values() for j,_ in items)
        for i,items in options.items():
            if len(items)==1 and counts[items[0][0]]==1:
                result[i] = items[0]
    return result


def amounts(rows: list[dict], previous: list[dict], target: int | None,
            adjustment_present: bool) -> tuple[str,list[int],list[str]]:
    """Select one coherent DART basis before comparing any Epic amount."""
    raw = [int(x["규칙원"]) for x in rows]
    cells = [x["원문위치"] for x in rows]
    original = (rows[0]["기준"] if rows else "NONE",raw,cells)
    if (not rows or not target or target<=0 or adjustment_present or
            any(x["기준"]!="GROSS" for x in rows)):
        return original

    def valid(values: list[int]) -> bool:
        return (len(values)==len(raw) and sum(values)<sum(raw)
                and all(0<=v<=g for v,g in zip(values,raw))
                and abs(sum(values)-target)<=min(1_000_000,target//1000))

    if all(x.get("외부매출원") for x in rows):
        external = [int(x["외부매출원"]) for x in rows]
        if valid(external):
            return "EXTERNAL",external,cells
    if all(x.get("부문조정원") for x in rows):
        net = [g+int(x["부문조정원"]) for g,x in zip(raw,rows)]
        if valid(net):
            return "NET",net,cells
    # Same filing and identical unique segment set, never select a table via Epic proximity.
    prior = {x["공시명"]:x for x in previous}
    if (len(prior)==len(rows)==len(previous) and set(prior)=={x["공시명"] for x in rows}
            and all(x["접수번호"]==rows[0]["접수번호"] and x["원문위치"] and
                    (x["기준"] in ("reported","external","net","외부매출 행","부문별 제거 반영")
                     or "외부고객" in x["기준"]) for x in previous)
            and len({x["기준"] for x in previous})==1):
        ordered = [prior[x["공시명"]] for x in rows]
        alternative = [int(x["규칙원"]) for x in ordered]
        if valid(alternative):
            return "DART_RECONCILED",alternative,[x["원문위치"] for x in ordered]
    return original


def quarters(period: str) -> list[str]:
    if not re.fullmatch(r"\d{4}Q[1-4]",period):
        raise ValueError("기간은 YYYYQ1~YYYYQ4")
    return [f"{period[:4]}-{3*i:02}" for i in range(1,int(period[-1])+1)]


def verdict(value: int | None, expected: int | None) -> str:
    if value is None or expected is None:
        return "UNPAIRED"
    if value==expected:
        return "EXACT"
    return "NEAR" if abs(value-expected)*1000<=abs(expected) else "DIFFERENT"


def evaluate(db: sqlite3.Connection, meta: dict, refs: list[dict], prior: list[dict],
             months: list[str]) -> tuple[dict,list[dict]]:
    code = meta["종목코드"]
    params = (code,months[0],months[-1])
    periods = db.execute("""SELECT period,status,adjustment_krw,gap_krw,total_krw FROM epic_period
        WHERE code=? AND sheet='FS-Q' AND period BETWEEN ? AND ? ORDER BY period""",params).fetchall()
    epic = db.execute("""SELECT label,row_no,count(*),sum(amount_krw) FROM epic_segments
        WHERE code=? AND sheet='FS-Q' AND period BETWEEN ? AND ?
        GROUP BY label,row_no ORDER BY row_no""",params).fetchall()
    status = periods[-1][1] if periods and periods[-1][0]==months[-1] else "MISSING"
    # Mixed, partial or unreconciled presentations do not establish a net basis.
    adj = len(periods)!=len(months) or any(
        adjustment is not None or state not in ("BALANCED","GAP") or abs(gap)*1000>sales
        for _,state,adjustment,gap,sales in periods)
    target = int(meta["연결원"]) if meta.get("연결원") else None
    basis, values, cells = amounts(refs,prior,target,adj)
    matched = links(refs,[e[0] for e in epic])
    used = {x[0] for x in matched.values()}
    pairs = [(i,*matched.get(i,(None,""))) for i in range(len(refs))]
    pairs += [(None,j,"") for j in range(len(epic)) if j not in used]
    details = []
    for i,j,how in pairs:
        ref = refs[i] if i is not None else {}
        label,row,n,ytd = epic[j] if j is not None else (None,None,0,None)
        if n != len(months):
            ytd = None
        amount = values[i] if i is not None else None
        details.append(dict(code=code,receipt=meta["접수번호"],dart_label=ref.get("공시명"),
            epic_label=label,method=how,dart_cell=cells[i] if i is not None else None,
            epic_row=row,quarters=n,original_krw=int(ref["규칙원"]) if ref else None,
            basis=basis,dart_krw=amount,epic_krw=ytd,verdict=verdict(ytd,amount)))
    marks = Counter(x["verdict"] for x in details)
    full = bool(details) and not marks["DIFFERENT"] and not marks["UNPAIRED"]
    if status in ("MISSING","EMPTY","NO_DATA","NO_TABLE") or not epic:
        route = "SOURCE"
    elif not refs:
        route = "DART_TABLE"
    elif any(e[2]!=len(months) for e in epic):
        route = "INCOMPLETE"
    elif marks["UNPAIRED"]:
        route = "SCOPE"
    elif marks["DIFFERENT"]:
        route = "BASIS"
    elif status!="BALANCED" or basis in ("UNKNOWN","REVIEW","BUSINESS","BUSINESS_GROSS") or not target:
        route = "REVIEW"
    else:
        route = "RULE_MATCH"
    return dict(code=code,company=meta["기업"],receipt=meta["접수번호"],basis=basis,
                period_status=status,compared=marks["EXACT"]+marks["NEAR"]+marks["DIFFERENT"],
                close_rows=marks["EXACT"]+marks["NEAR"],different=marks["DIFFERENT"],
                unpaired=marks["UNPAIRED"],all_close=int(full),route=route),details


def grouped(path: Path) -> dict:
    records = defaultdict(list)
    for row in read(path):
        records[row["종목코드"]].append(row)
    return records


def insert(db: sqlite3.Connection, table: str, row: dict) -> None:
    db.execute(f"INSERT INTO {table} VALUES({','.join('?' for _ in row)})",tuple(row.values()))


def run(period: str, members: Path, excel: Path, dart: Path, destination: Path) -> None:
    months = quarters(period)
    roster = read(members)
    codes = {r["code"] for r in roster}
    if not codes or len(codes)!=len(roster) or not all(re.fullmatch("[0-9A-Z]{6}",c) for c in codes):
        raise ValueError("종목코드 누락 또는 중복")
    summary = grouped(dart/"rule_v3/summary.csv")
    refs = grouped(dart/"rule_v3/matches.csv")
    previous = grouped(dart/"rule_v2/matches.csv") if (dart/"rule_v2/matches.csv").exists() else {}
    hashes = {x["receipt"]:x["sha256"] for x in read(dart/"reports.csv")} if (dart/"reports.csv").exists() else {}
    destination.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=destination) as tmp:
        file = Path(tmp)/"reconcile.sqlite"
        with closing(sqlite3.connect(file)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript((HERE/"schema.sql").read_text(encoding="utf8").split("CREATE TABLE epic_dart_check")[0])
            db.executescript((HERE/"reconcile.sql").read_text(encoding="utf8"))
            db.execute("INSERT INTO run VALUES(?)",(period,))
            for member in roster:
                c = member["code"]
                if len(summary.get(c,[]))!=1:
                    raise ValueError(f"{c} DART summary 누락 또는 중복")
                meta = summary[c][0]
                if any(r["접수번호"]!=meta["접수번호"] for r in refs[c]):
                    raise ValueError(f"{c} 접수번호 불일치")
                ingest(db,c,member["name"],excel)
                if not refs[c] and meta["접수번호"] in hashes:
                    from hierarchy import recover
                    refs[c]=recover(meta,hashes[meta["접수번호"]],period)
                result,details = evaluate(db,meta,refs[c],previous.get(c,[]),months)
                insert(db,"review",result)
                for detail in details:
                    insert(db,"comparison",detail)
            db.commit()
            print(db.execute("SELECT count(*),sum(compared),sum(close_rows),sum(all_close),sum(all_close*(period_status='BALANCED')) FROM review").fetchone())
            print(db.execute("SELECT route,count(*) FROM review GROUP BY route").fetchall())
        file.replace(destination/file.name)


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--period",default="2026Q3")
    p.add_argument("--members",type=Path,default=ROOT/"kospi200/members.csv")
    p.add_argument("--excel",type=Path,default=ROOT/"results/epic_excel")
    p.add_argument("--destination",type=Path)
    args=p.parse_args()
    run(args.period,args.members,args.excel,ROOT/"results"/args.period,
        args.destination or OUT/args.period)
