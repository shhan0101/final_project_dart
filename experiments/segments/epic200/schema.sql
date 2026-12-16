-- SQLite and PostgreSQL. Load into an isolated schema on PostgreSQL.
CREATE TABLE epic_company (
 code TEXT PRIMARY KEY CHECK(length(code)=6), member_name TEXT NOT NULL,
 workbook_name TEXT NOT NULL, source_file TEXT NOT NULL, sha256 TEXT NOT NULL UNIQUE,
 template TEXT NOT NULL, parser_version TEXT NOT NULL
);
CREATE TABLE epic_period (
 code TEXT NOT NULL REFERENCES epic_company(code),
 sheet TEXT NOT NULL CHECK(sheet IN ('FS-Q','FS-A')),
 period TEXT NOT NULL, source_column TEXT NOT NULL,
 total_krw BIGINT, segment_count INTEGER NOT NULL, segment_sum_krw BIGINT,
 adjustment_krw BIGINT, gap_krw BIGINT, status TEXT NOT NULL,
 PRIMARY KEY(code,sheet,period)
);
CREATE TABLE epic_line (
 code TEXT NOT NULL, sheet TEXT NOT NULL, row_no INTEGER NOT NULL,
 label TEXT NOT NULL, section TEXT NOT NULL, role TEXT NOT NULL,
 parent_row INTEGER, unit TEXT NOT NULL, metric TEXT,
 PRIMARY KEY(code,sheet,row_no),
 FOREIGN KEY(code) REFERENCES epic_company(code),
 FOREIGN KEY(code,sheet,parent_row) REFERENCES epic_line(code,sheet,row_no)
);
CREATE TABLE epic_value (
 code TEXT NOT NULL, sheet TEXT NOT NULL, period TEXT NOT NULL,
 row_no INTEGER NOT NULL, raw_value TEXT NOT NULL, amount_krw BIGINT,
 PRIMARY KEY(code,sheet,period,row_no),
 FOREIGN KEY(code,sheet,period) REFERENCES epic_period(code,sheet,period),
 FOREIGN KEY(code,sheet,row_no) REFERENCES epic_line(code,sheet,row_no)
);
CREATE INDEX epic_value_line ON epic_value(code,sheet,row_no);
CREATE INDEX epic_status ON epic_period(sheet,period,status);
CREATE VIEW epic_facts AS
 SELECT v.code,c.workbook_name,v.sheet,v.period,l.label,l.section,l.role,l.metric,
 l.unit,v.raw_value,v.amount_krw,p.source_column || CAST(v.row_no AS TEXT) AS cell,
 l.row_no,l.parent_row,p.status,p.total_krw,p.segment_sum_krw,p.adjustment_krw,p.gap_krw
 FROM epic_value v JOIN epic_line l USING(code,sheet,row_no)
 JOIN epic_period p USING(code,sheet,period) JOIN epic_company c USING(code);
CREATE VIEW epic_segments AS
 SELECT *, CASE WHEN status='BALANCED' AND segment_sum_krw>0
 THEN CAST(amount_krw AS DOUBLE PRECISION)/segment_sum_krw END AS share_before_adjustments
 FROM epic_facts WHERE role='segment';
CREATE VIEW epic_reconciled AS SELECT * FROM epic_segments WHERE status='BALANCED';
CREATE TABLE epic_dart_check (
 code TEXT NOT NULL REFERENCES epic_company(code), through_month TEXT NOT NULL,
 seq INTEGER NOT NULL, epic_label TEXT, epic_row INTEGER, quarters INTEGER NOT NULL,
 epic_ytd_krw BIGINT, receipt TEXT, dart_label TEXT, dart_cell TEXT, dart_basis TEXT,
 dart_krw BIGINT, delta_krw BIGINT, verdict TEXT NOT NULL, candidate_state TEXT, link_method TEXT,
 PRIMARY KEY(code,through_month,seq)
);
CREATE VIEW epic_review AS
 SELECT p.*,c.workbook_name FROM epic_period p JOIN epic_company c USING(code)
 WHERE p.status NOT IN ('BALANCED','NO_DATA');
-- Include companies with no September column in this snapshot.
CREATE VIEW epic_2026q3_review AS
 WITH comparison AS (
   SELECT code, COUNT(*) AS entries, COUNT(delta_krw) AS comparable,
          SUM(CASE WHEN verdict IN ('EXACT','NEAR') THEN 1 ELSE 0 END) AS close_rows
   FROM epic_dart_check WHERE through_month='2026-09' GROUP BY code
 )
 SELECT c.code,c.workbook_name,COALESCE(p.status,'MISSING') AS status,
        p.segment_count,p.total_krw,p.segment_sum_krw,p.adjustment_krw,p.gap_krw,
        d.entries,d.comparable,d.close_rows,
        CASE WHEN p.status='BALANCED' AND d.entries=d.close_rows THEN 1 ELSE 0 END AS both_checks
 FROM epic_company c LEFT JOIN epic_period p
 ON c.code=p.code AND p.sheet='FS-Q' AND p.period='2026-09'
 LEFT JOIN comparison d ON d.code=c.code;
