PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS filings(
 receipt TEXT PRIMARY KEY, code TEXT, company TEXT, period TEXT, sha256 TEXT,
 scope TEXT, metric TEXT, statement_krw INTEGER, status TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS segment_revenues(
 cell_id TEXT PRIMARY KEY,receipt TEXT REFERENCES filings ON DELETE CASCADE,
 segment TEXT, basis TEXT, raw TEXT, scale INTEGER, amount_krw INTEGER,
 xbrl_krw INTEGER, diff_krw INTEGER, status TEXT, method TEXT, context TEXT,
 evidence TEXT, UNIQUE(receipt,segment,basis));
CREATE TABLE IF NOT EXISTS themes(name TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS segment_amounts(
 cell_id TEXT PRIMARY KEY REFERENCES segment_revenues(cell_id) ON DELETE CASCADE,
 gross_krw INTEGER, internal_krw INTEGER, external_krw INTEGER,
 source_cells TEXT NOT NULL,
 weight_basis TEXT NOT NULL CHECK(weight_basis IN
 ('EXTERNAL','CALCULATED_EXTERNAL','GROSS','UNKNOWN','NET','NET_INTEREST','INCOMPLETE')),
 numerator_krw INTEGER, denominator_krw INTEGER, segment_weight REAL);
CREATE VIEW IF NOT EXISTS segment_weights AS
SELECT f.receipt,f.code,f.company,f.period,f.scope,f.metric,s.segment,s.basis,s.amount_krw,s.status,a.*
FROM segment_amounts a JOIN segment_revenues s USING(cell_id) JOIN filings f USING(receipt);
CREATE VIEW IF NOT EXISTS theme_weights AS
SELECT w.*,m.theme,m.relation,CASE WHEN m.relation='direct' THEN w.segment_weight END AS direct_weight
FROM segment_weights w JOIN theme_matches m USING(cell_id);
CREATE TABLE IF NOT EXISTS theme_matches(
 cell_id TEXT REFERENCES segment_revenues ON DELETE CASCADE,
 theme TEXT REFERENCES themes, relation TEXT CHECK(relation IN ('direct','partial','indirect')),
 evidence TEXT NOT NULL, reason TEXT NOT NULL, source TEXT NOT NULL,
 PRIMARY KEY(cell_id,theme));
CREATE TABLE IF NOT EXISTS review_queue(
 receipt TEXT REFERENCES filings ON DELETE CASCADE, stage TEXT, target TEXT,
 reason TEXT, PRIMARY KEY(receipt,stage,target));
CREATE VIEW IF NOT EXISTS theme_revenue AS
SELECT f.code,f.company,f.period,f.scope,f.metric,s.segment,s.basis,s.amount_krw AS segment_krw,
 m.theme,m.relation,CASE WHEN m.relation='direct' AND s.status IN ('XBRL_MATCH','SINGLE_SEGMENT','XML_ONLY')
 THEN s.amount_krw END AS attributable_krw,m.evidence,m.reason,s.cell_id,s.status
FROM theme_matches m JOIN segment_revenues s USING(cell_id) JOIN filings f USING(receipt);
