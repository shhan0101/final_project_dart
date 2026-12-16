CREATE TABLE run(period TEXT PRIMARY KEY);
CREATE TABLE review(
 code TEXT PRIMARY KEY REFERENCES epic_company(code),company TEXT NOT NULL, receipt TEXT NOT NULL,
 basis TEXT NOT NULL,period_status TEXT NOT NULL,compared INTEGER NOT NULL,close_rows INTEGER NOT NULL,
 different INTEGER NOT NULL,unpaired INTEGER NOT NULL,all_close INTEGER NOT NULL,route TEXT NOT NULL
);
CREATE TABLE comparison(
 code TEXT NOT NULL REFERENCES review(code), receipt TEXT NOT NULL,
 dart_label TEXT,epic_label TEXT,method TEXT NOT NULL,dart_cell TEXT,epic_row INTEGER,
 quarters INTEGER NOT NULL,original_krw BIGINT,basis TEXT NOT NULL,dart_krw BIGINT,epic_krw BIGINT,
 verdict TEXT NOT NULL
);
CREATE INDEX cmp_company ON comparison(code);
CREATE VIEW agent_queue AS SELECT * FROM review WHERE route IN ('SCOPE','BASIS','DART_TABLE','REVIEW');
