"""One read-only snapshot of public ETF data and the latest finished DART run."""
from pathlib import Path
from dotenv import dotenv_values
import psycopg
from psycopg.rows import dict_row

FIN_PERIOD = "2026-09"  # company_financials 3분기 3개월 단독


def read_snapshot():
    root = Path(__file__).resolve().parents[2]
    url = dotenv_values(root / ".env", interpolate=False)["SUPABASE_DB_URL"]
    with psycopg.connect(url, sslmode="require", connect_timeout=10, row_factory=dict_row,
                         options="-c default_transaction_read_only=on") as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        db.execute("SET LOCAL statement_timeout = '35s'")
        dates = db.execute("""
            SELECT base_date FROM public.theme_etf INTERSECT SELECT base_date FROM public.etf_holding
            ORDER BY base_date DESC LIMIT 30
        """).fetchall()
        days = sorted(x["base_date"] for x in dates)
        if not days:
            raise ValueError("ETF 편입 내역 없음")
        day = days[-1]
        run = db.execute("""
            SELECT run_id, period, model FROM financial.extraction_runs WHERE finished_at IS NOT NULL
            ORDER BY period DESC, finished_at DESC, run_id DESC LIMIT 1
        """).fetchone()
        funds = db.execute("""
            SELECT e.etf_code AS code,e.etf_name AS name,e.theme_groups AS themes,
                   e.운용사 AS manager,e.상장일 AS listed,e.기초지수 AS benchmark,
                   coalesce(b.운용방식,c.운용방식) AS mode,b.순도_대상 AS eligibility,
                   b.지수_산출기관 AS org,b.유니버스 AS universe,b.종목선정 AS pick,
                   b.가중방식 AS weight,b.종목캡 AS cap,b.종목수 AS n,b.정기변경 AS rebal,
                   b.기준일 AS base_date,b.기준지수 AS base_val,b.종목별_편입사유_공개 AS reason_public,
                   b.출처_접수번호 AS rcp,b.출처_문서 AS doc,b.규칙_상세->>'수준' AS level,
                   b.규칙_상세->>'펀드_종목선정' AS active_pick
            FROM public.theme_etf e LEFT JOIN public.etf_classification c USING(etf_code)
            LEFT JOIN public.etf_selection_basis b USING(etf_code)
            WHERE e.base_date=%s ORDER BY e.etf_code
        """,(day,)).fetchall()
        holdings = db.execute("""
            SELECT base_date AS day,etf_code AS fund,company_code AS code,stock_name AS name,
                   "weight%%" AS weight FROM public.etf_holding WHERE base_date=ANY(%s)
            ORDER BY base_date,etf_code,weight DESC NULLS LAST,company_code
        """,(days,)).fetchall()
        sales = db.execute("""
            SELECT r.company_code AS code,r.company_name AS name,r.parent_name AS parent,
                   r.item_name AS item,r.revenue_ratio AS ratio,t.status,r.receipt_no AS receipt,
                   r.currency,r.total_revenue AS total,r.revenue,r.source_ref AS cell,r.item_kind AS kind,
                   t.theme_name AS label,t.reason,t.evidence,t.relation,t.verdict,t.sub_themes AS subs
            FROM financial.segment_revenues r
            LEFT JOIN financial.segment_themes t USING(run_id,company_code,segment_id)
            WHERE r.run_id=%s ORDER BY r.company_code,r.revenue_ratio DESC,r.segment_id
        """,(run["run_id"],)).fetchall() if run else []
        prices = db.execute("""
            WITH bounds AS (
              SELECT max(base_date) AS d FROM public.stock_daily WHERE base_date<=%s
            ), dates AS (
              SELECT d, max(base_date) FILTER(WHERE base_date<=d-interval '1 month') AS m1,
                     max(base_date) FILTER(WHERE base_date<=d-interval '3 month') AS m3,
                     min(base_date) FILTER(WHERE base_date>=date_trunc('year',d)) AS y
              FROM public.stock_daily CROSS JOIN bounds GROUP BY d
            )
            SELECT ticker AS code,d,m1,m3,max(종가) FILTER(WHERE base_date=d) AS price,
                   max(종가) FILTER(WHERE base_date=m1) AS prev1,
                   max(종가) FILTER(WHERE base_date=m3) AS prev3,
                   max(종가) FILTER(WHERE base_date=y) AS first_price,
                   max(시가총액) FILTER(WHERE base_date=d) AS cap,
                   max(거래대금) FILTER(WHERE base_date=d) AS turnover
            FROM public.stock_daily CROSS JOIN dates WHERE base_date IN (d,m1,m3,y)
              AND ticker IN (SELECT company_code FROM public.etf_holding WHERE base_date=%s)
            GROUP BY ticker,d,m1,m3
        """,(day,day)).fetchall()
        financials = db.execute("""
            SELECT company_code AS code,period,revenue,operating_profit AS op,total_assets AS assets,
                   total_liabilities AS debt
            FROM financial.company_financials
            WHERE period=%s AND company_code IN (SELECT company_code FROM public.etf_holding WHERE base_date=%s)
        """,(FIN_PERIOD,day)).fetchall()
        return days,run,funds,holdings,sales,prices,financials