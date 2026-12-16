"""Experimental only. Disabled until the segment extractor is ready."""
if __name__ == "__main__":
    raise SystemExit("Draft disabled: segment extraction is not validated.")
import csv
import sqlite3
from pathlib import Path
from epic200 import build

root = Path(__file__).resolve().parent
results = root / "results"
out = results / "supabase_etf_20261214"
out.mkdir(exist_ok=True)
with (results / "etf_20261214_match.csv").open(encoding="utf-8-sig") as f:
    members = list(csv.DictReader(f))
assert len(set(m["company_code"] for m in members)) == len(members) == 765
db = sqlite3.connect(results / "epic_etf_20261214.sqlite")
db.execute("PRAGMA foreign_keys=ON")
if not db.execute("SELECT count(*) FROM sqlite_master WHERE name='epic_company'").fetchone()[0]:
    db.executescript((root / "epic200/schema.sql").read_text(encoding="utf-8"))
for m in members:
    code = m["company_code"]
    if not m["excel_path"]:
        continue
    path = root / m["excel_path"].replace(chr(92), "/")
    old = db.execute("SELECT sha256 FROM epic_company WHERE code=?", (code,)).fetchone()
    if old and old[0] == build.hashlib.sha256(path.read_bytes()).hexdigest():
        continue
    try:
        with db:
            if old:
                for table in ("epic_value","epic_line","epic_period","epic_company"):
                    db.execute(f"DELETE FROM {table} WHERE code=?", (code,))
            build.ingest(db, code, m["name"], path.parent)
    except Exception as exc:
        print(code, exc, flush=True)
        if old:
            raise
print(db.execute("select count(*) from epic_company").fetchone())

import shutil
schema = (root / "etf_financial.sql").read_text(encoding="utf-8")
# Replay the portable constraints locally before packaging.
db.execute("ATTACH ':memory:' AS checkdb")
check = sqlite3.connect(":memory:")
check.execute("PRAGMA foreign_keys=ON")
check.executescript(schema.replace("CREATE SCHEMA financial;", "").replace("financial.", "").replace("DEFAULT now()", "DEFAULT CURRENT_TIMESTAMP"))

def export(table, rows):
    columns = [r[1] for r in check.execute(f"pragma table_info({table})")]
    with (out / (table + ".csv")).open("w", encoding="utf-8", newline="") as file:
        write = csv.writer(file).writerow
        write(columns)
        for row in rows:
            write(row)
    with (out / (table + ".csv")).open(encoding="utf-8", newline="") as file:
        reader = csv.reader(file)
        assert next(reader) == columns
        check.executemany(f"INSERT INTO {table} VALUES({','.join('?' for _ in columns)})",
                          ([x or None for x in row] for row in reader))
    print(table, check.execute(f"select count(*) from {table}").fetchone()[0])

loaded = {r[0] for r in db.execute("select code from epic_company")}
assert loaded == {m["company_code"] for m in members if m["excel_path"]}
export("companies", ((m["company_code"], m["name"], m["market"], m["cik"],
                      str(m["company_code"] in loaded).lower()) for m in members))
export("dart_filings", ((r,m["company_code"],"2026Q3",None,
        "https://dart.fss.or.kr/dsaf001/main.do?rcpNo="+r,"INDEX_ONLY")
        for m in members if (r:=m["receipt_2026Q3"])))
metrics = ["sales","operating_revenue","insurance_result","operating_profit",
           "net_income","consolidated_net_income","assets","liabilities"]
pivot = ",".join(f"max(case when metric='{m}' then amount_krw end)" for m in metrics)
db.execute(f"""CREATE TEMP TABLE fin AS
 SELECT 'EPIC-'||p.code||'-'||p.period AS id,p.code,p.period,'UNKNOWN' AS scope,'EPIC' AS source,
 {pivot},c.source_file,p.sheet,p.source_column,p.status,p.gap_krw,NULL AS receipt_no
 FROM epic_period p JOIN epic_company c USING(code)
 JOIN epic_value v USING(code,sheet,period) JOIN epic_line l USING(code,sheet,row_no)
 WHERE (p.sheet='FS-A' AND p.period<='2025') OR (p.sheet='FS-Q' AND p.period<='2026-09')
 GROUP BY p.code,p.sheet,p.period
 HAVING sum(CASE WHEN metric IN {tuple(metrics)} OR (role<>'metric' AND unit='KRW_million') THEN 1 ELSE 0 END)>0""")
db.execute("CREATE UNIQUE INDEX fin_key ON fin(code,sheet,period)")
export("company_financials",db.execute("select * from fin order by id"))
export("business_segments",db.execute("""SELECT f.id||'-'||l.row_no,f.id,l.label,l.section,l.role,
 v.amount_krw,NULL,NULL,NULL,'UNVERIFIED',f.source_column||l.row_no,l.parent_row,NULL
 FROM fin f JOIN epic_value v USING(code,sheet,period) JOIN epic_line l USING(code,sheet,row_no)
 WHERE l.role<>'metric' AND l.unit='KRW_million'
 ORDER BY f.id,l.row_no"""))
export("segment_themes",[])
assert not check.execute("pragma foreign_key_check").fetchall()
print(check.execute("""select count(distinct company_code),count(distinct case when period='2026-09' then company_code end),
 count(distinct case when period='2026-09' and balance_status='BALANCED' then company_code end)
 from company_financials f join business_segments b on f.id=b.financial_id where segment_type='segment'""").fetchone())
print(check.execute("select count(distinct company_code),min(period),max(period) from company_financials").fetchone())
shutil.copy(root / "etf_financial.sql", out)
shutil.make_archive(str(out),"zip",out)
