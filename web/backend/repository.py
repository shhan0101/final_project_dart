"""Read one consistent snapshot from Supabase. No model or evaluation inputs."""
from pathlib import Path
import psycopg
from dotenv import dotenv_values
from psycopg.rows import dict_row


def read_snapshot():
    root = Path(__file__).resolve().parents[2]
    url = dotenv_values(root / ".env", interpolate=False)["SUPABASE_DB_URL"]
    with psycopg.connect(url, sslmode="require", connect_timeout=8, row_factory=dict_row,
                         options="-c default_transaction_read_only=on") as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        db.execute("SET LOCAL statement_timeout = '20s'")
        day = db.execute("""
            SELECT max(base_date) AS day FROM (
                SELECT base_date FROM public.theme_etf
                INTERSECT SELECT base_date FROM public.etf_holding
            ) dates
        """).fetchone()["day"]
        funds = db.execute("""
            SELECT e.etf_code AS code, e.etf_name AS name, e.theme_groups AS themes,
                   e.운용사 AS manager, e.기초지수 AS benchmark, c.운용방식 AS mode,
                   b.순도_대상 AS eligibility
            FROM public.theme_etf e LEFT JOIN public.etf_classification c USING(etf_code)
            LEFT JOIN public.etf_selection_basis b USING(etf_code)
            WHERE e.base_date=%s ORDER BY e.etf_code
        """, (day,)).fetchall()
        holdings = db.execute("""
            SELECT etf_code AS fund, company_code AS code, stock_name AS name,
                   "weight%%" AS weight FROM public.etf_holding WHERE base_date=%s
            ORDER BY weight DESC NULLS LAST, company_code
        """, (day,)).fetchall()
        period = db.execute("SELECT max(period) AS p FROM financial.revenue_weights WHERE receipt_no IS NOT NULL").fetchone()["p"]
        sales = db.execute("""
            SELECT company_code AS code, parent_name AS parent, item_name AS item,
                   revenue_ratio AS ratio, detail_status AS status, receipt_no AS receipt
            FROM financial.revenue_weights WHERE period=%s AND receipt_no IS NOT NULL
            ORDER BY revenue_ratio DESC NULLS LAST
        """, (period,)).fetchall()
    return day, period, funds, holdings, sales
