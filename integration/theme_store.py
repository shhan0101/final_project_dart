"""Direct V3 output. Only finished runs are eligible for downstream consumption."""
import json
from hashlib import sha256
from pathlib import Path
from uuid import uuid4


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             allow_nan=False, default=str).encode()).hexdigest()


def connect():
    import psycopg
    from dotenv import dotenv_values
    env = dotenv_values(Path(__file__).resolve().parents[1] / ".env", interpolate=False)
    return psycopg.connect(env["SUPABASE_DB_URL"], sslmode="require", connect_timeout=10,
                           autocommit=True)


class ThemeStore:
    def __init__(self, db, extraction, settings, count):
        from psycopg.types.json import Jsonb
        self.db = db
        self.id = uuid4()
        self.manifest = {}
        self.count = count
        from report_period import from_context
        period = from_context(settings["period"]).end.replace(".", "-")
        self.settings_hash = digest(settings)
        with db.transaction():
            for table in ("segment_revenues", "segment_themes"):
                if not db.execute("SELECT has_table_privilege(%s, 'INSERT')",
                                  ("financial." + table,)).fetchone()[0]:
                    raise PermissionError(table)
            db.execute("""INSERT INTO financial.extraction_runs
                (run_id,extraction_id,period_context,period,model,settings,expected_companies)
                VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                (self.id, extraction, settings["period"], period, settings["model"], Jsonb(settings), count))

    def write(self, company, mappings):
        from psycopg.types.json import Jsonb
        code = company["code"]
        by_id = {m["segment_id"]: m for m in mappings}
        if len(by_id) != len(mappings) or (not company.get("review") and
                set(by_id) != {r["segment_id"] for r in company["items"]}):
            raise ValueError("incomplete theme mapping")
        refs = {k: company[k] for k in ("source","composition","method","recovery","weight_review",
                                        "statement_cell","total_source","adjustments")
                if k in company}
        checksum = digest([company, mappings])
        if code in self.manifest:
            raise ValueError("duplicate company")
        rows = company["items"]
        with self.db.transaction(), self.db.cursor() as cur:
            cur.executemany("""INSERT INTO financial.segment_revenues
                (run_id,company_code,segment_id,company_name,receipt_no,filing_sha256,scope,
                 currency,total_revenue,parent_name,item_name,item_kind,revenue,revenue_ratio,source_ref)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                [(self.id,code,r["segment_id"],company["company"],company["receipt"],
                  company["filing_sha"],company.get("scope"),company["currency"],company["total"],
                  r.get("parent_name"),r["segment_name"],r["kind"],r["segment_revenue"],
                  r["weight"],r.get("ref")) for r in rows])
            cur.executemany("""INSERT INTO financial.segment_themes
                (run_id,company_code,segment_id,theme_name,relation,status,verdict,reason,evidence,sub_themes)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                [(self.id,code,r["segment_id"],m.get("theme"),m.get("relation"),
                  m.get("status","unmapped"),m.get("verdict"),m.get("reason"),
                  Jsonb(m.get("evidence")),Jsonb(m.get("subs",[])))
                 for r in rows for m in [by_id.get(r["segment_id"], {})]])
        self.manifest[code] = dict(receipt=company["receipt"], filing_sha=company["filing_sha"],
                                   usage=company.get("theme_usage",[]),
                                   review=company.get("review"), source_refs=refs, count=len(rows),
                                   result_sha256=checksum)

    def finish(self, budget):
        from psycopg.types.json import Jsonb
        if len(self.manifest) != self.count:
            raise ValueError("incomplete company manifest")
        items = sum(r["count"] for r in self.manifest.values())
        result = self.db.execute("""UPDATE financial.extraction_runs SET finished_at=now(),
            calls=%s, estimated_usd=%s, result_sha256=%s, company_manifest=%s
            WHERE run_id=%s AND finished_at IS NULL AND expected_companies=%s
            AND (SELECT count(*) FROM financial.segment_revenues WHERE run_id=%s)=%s
            AND (SELECT count(*) FROM financial.segment_themes WHERE run_id=%s)=%s""",
            (budget.calls,budget.cost,digest([self.settings_hash,self.manifest]),Jsonb(self.manifest),
             self.id,self.count,self.id,items,self.id,items))
        if result.rowcount != 1:
            raise ValueError("incomplete theme run")
        return self.id
