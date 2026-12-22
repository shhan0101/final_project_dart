-- PostgreSQL / Supabase. Fresh private schema only. No API grants.
BEGIN;
CREATE SCHEMA financial;
CREATE TABLE financial.companies (
 company_code text PRIMARY KEY CHECK(length(company_code)=6),
 company_name text NOT NULL, market text NOT NULL,
 corp_code text UNIQUE CHECK(length(corp_code)=8), has_workbook boolean
);
CREATE TABLE financial.dart_filings (
 receipt_no text PRIMARY KEY CHECK(length(receipt_no)=14),
 company_code text NOT NULL REFERENCES financial.companies(company_code),
 report_period text NOT NULL, published_at timestamptz, dart_url text NOT NULL,
 verification_status text NOT NULL DEFAULT 'PENDING', UNIQUE(receipt_no,company_code)
);
CREATE TABLE financial.company_financials (
 id text PRIMARY KEY DEFAULT gen_random_uuid()::text, company_code text NOT NULL REFERENCES financial.companies(company_code),
 period text NOT NULL, scope text NOT NULL, source text NOT NULL,
 revenue bigint, operating_revenue bigint, insurance_result bigint,
 operating_profit bigint, net_income bigint, consolidated_net_income bigint,
 total_assets bigint, total_liabilities bigint,
 source_file text, sheet text, source_column text,
 balance_status text NOT NULL DEFAULT 'PENDING', gap_krw bigint, receipt_no text,
 FOREIGN KEY(receipt_no,company_code) REFERENCES financial.dart_filings(receipt_no,company_code)
);
CREATE INDEX company_period ON financial.company_financials(company_code,period);
CREATE TABLE financial.business_segments (
 id text PRIMARY KEY DEFAULT gen_random_uuid()::text, financial_id text NOT NULL REFERENCES financial.company_financials(id),
 segment_name text NOT NULL, section text NOT NULL, segment_type text NOT NULL,
 segment_revenue bigint, external_revenue bigint, internal_revenue bigint,
 revenue_ratio numeric, verification_status text NOT NULL DEFAULT 'PENDING',
 source_cell text, parent_row integer, evidence text,
 UNIQUE(financial_id,source_cell)
);
CREATE TABLE financial.segment_themes (
 segment_id text NOT NULL REFERENCES financial.business_segments(id),
 theme_name text NOT NULL, relation text NOT NULL CHECK(relation IN ('direct','partial','indirect','unrelated','unknown')),
 reason text NOT NULL, evidence text NOT NULL, model_version text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(segment_id,theme_name,model_version)
);
CREATE INDEX filings_by_company ON financial.dart_filings(company_code,report_period);
ALTER TABLE financial.companies ENABLE ROW LEVEL SECURITY;
ALTER TABLE financial.dart_filings ENABLE ROW LEVEL SECURITY;
ALTER TABLE financial.company_financials ENABLE ROW LEVEL SECURITY;
ALTER TABLE financial.business_segments ENABLE ROW LEVEL SECURITY;
ALTER TABLE financial.segment_themes ENABLE ROW LEVEL SECURITY;
COMMIT;

SELECT table_name FROM information_schema.tables
WHERE table_schema = 'financial' AND table_type = 'BASE TABLE'
ORDER BY table_name;
