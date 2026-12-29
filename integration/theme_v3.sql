-- Install in an empty destination. The replacement transaction is separate.
CREATE TABLE financial.extraction_runs (
    run_id uuid PRIMARY KEY,
    extraction_id text NOT NULL,
    period_context text NOT NULL,
    period text NOT NULL CHECK (period ~ '^[0-9]{4}-(03|06|09|12)$'),
    model text NOT NULL,
    settings jsonb NOT NULL,
    expected_companies integer NOT NULL CHECK (expected_companies > 0),
    company_manifest jsonb NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    result_sha256 text,
    calls integer,
    estimated_usd numeric,
    CHECK ((finished_at IS NULL) = (result_sha256 IS NULL))
);
CREATE TABLE financial.segment_revenues (
    run_id uuid NOT NULL REFERENCES financial.extraction_runs,
    company_code text NOT NULL,
    segment_id text NOT NULL,
    company_name text NOT NULL,
    receipt_no text NOT NULL,
    filing_sha256 text NOT NULL,
    scope text,
    currency text NOT NULL,
    total_revenue numeric,
    parent_name text,
    item_name text NOT NULL,
    item_kind text NOT NULL,
    revenue numeric,
    revenue_ratio numeric NOT NULL CHECK (revenue_ratio BETWEEN 0 AND 1),
    source_ref text,
    PRIMARY KEY (run_id, company_code, segment_id)
);
CREATE TABLE financial.segment_themes (
    run_id uuid NOT NULL,
    company_code text NOT NULL,
    segment_id text NOT NULL,
    theme_name text CHECK (theme_name IN ('AI','반도체','바이오/헬스케어','IT/소프트웨어','IT/하드웨어','은행','증권','보험','기타금융','2차전지','화장품/뷰티','식품/음료','여행/레저','소비재/유통','게임','미디어/엔터','전력','신재생에너지','자동차','로봇','조선','방산','원자력','에너지/화학','철강/금속','우주항공','통신','건설','기계','운송','기타')),
    relation text,
    status text NOT NULL,
    verdict text,
    reason text,
    evidence jsonb,
    sub_themes jsonb NOT NULL DEFAULT '[]',
    PRIMARY KEY (run_id, company_code, segment_id),
    FOREIGN KEY (run_id, company_code, segment_id) REFERENCES financial.segment_revenues
);
ALTER TABLE financial.extraction_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE financial.segment_revenues ENABLE ROW LEVEL SECURITY;
ALTER TABLE financial.segment_themes ENABLE ROW LEVEL SECURITY;

-- One latest common ETF snapshot, one completed run. Unknown amounts remain uncovered.
CREATE VIEW financial.etf_purity_holdings WITH (security_invoker=true) AS
WITH snapshot AS (
    SELECT max(base_date) AS day FROM (
        SELECT base_date FROM public.theme_etf INTERSECT SELECT base_date FROM public.etf_holding
    ) d
), active AS (
    SELECT run_id, period FROM financial.extraction_runs WHERE finished_at IS NOT NULL
    ORDER BY period DESC, finished_at DESC, run_id DESC LIMIT 1
), funds AS (
    SELECT e.base_date,e.etf_code,e.etf_name,e.theme_groups,b.순도_대상 AS eligibility,
           ARRAY(SELECT DISTINCT unnest(CASE trim(token)
             WHEN '금융' THEN ARRAY['은행','증권','보험','기타금융']
             WHEN '소비재' THEN ARRAY['화장품/뷰티','식품/음료','여행/레저','소비재/유통']
             WHEN '게임/미디어' THEN ARRAY['게임','미디어/엔터']
             WHEN '화학/철강' THEN ARRAY['에너지/화학','철강/금속']
             WHEN '건설(기타)' THEN ARRAY['건설']
             WHEN '기계(기타)' THEN ARRAY['기계']
             WHEN '운송(기타)' THEN ARRAY['운송']
             ELSE ARRAY[trim(token)] END)
             FROM unnest(string_to_array(e.theme_groups,'|')) token) AS targets
    FROM public.theme_etf e LEFT JOIN public.etf_selection_basis b USING(etf_code)
    WHERE e.base_date=(SELECT day FROM snapshot)
), items AS (
    SELECT r.company_code,r.revenue_ratio,r.receipt_no,
      CASE WHEN t.relation='direct' AND t.verdict='통과' AND t.theme_name <> '기타'
           THEN t.theme_name END AS theme
    FROM financial.segment_revenues r JOIN active a USING(run_id)
    LEFT JOIN financial.segment_themes t USING(run_id,company_code,segment_id)
), ratios AS (
    SELECT company_code, theme, sum(revenue_ratio) AS ratio
    FROM items GROUP BY company_code,theme
), valid AS (
    SELECT company_code FROM items GROUP BY company_code
    HAVING count(DISTINCT receipt_no)=1 AND abs(sum(revenue_ratio)-1)<=0.00001
)
SELECT f.base_date,f.etf_code,f.etf_name,f.theme_groups,f.eligibility,
       a.run_id,a.period,h.company_code,h.stock_name,h."weight%" AS weight_pct,
       cardinality(f.targets)>0 AND f.targets <@ ARRAY['AI','반도체','바이오/헬스케어','IT/소프트웨어','IT/하드웨어','은행','증권','보험','기타금융','2차전지','화장품/뷰티','식품/음료','여행/레저','소비재/유통','게임','미디어/엔터','전력','신재생에너지','자동차','로봇','조선','방산','원자력','에너지/화학','철강/금속','우주항공','통신','건설','기계','운송','기타'] AS valid_targets,
       CASE WHEN f.eligibility='포함' AND m.known>0 THEN h."weight%"*coalesce(m.matched,0) END AS contribution_pp,
       h."weight%"*greatest(0,1-coalesce(m.known,0)) AS unclassified_pp
FROM funds f JOIN public.etf_holding h USING(base_date,etf_code)
LEFT JOIN active a ON true
LEFT JOIN valid v ON v.company_code=h.company_code
LEFT JOIN LATERAL (
    SELECT sum(r.ratio) FILTER(WHERE r.theme IS NOT NULL) AS known,
           sum(r.ratio) FILTER(WHERE r.theme=ANY(f.targets)) AS matched
    FROM ratios r WHERE r.company_code=v.company_code
) m ON true;

CREATE VIEW financial.etf_purity WITH (security_invoker=true) AS
SELECT base_date,etf_code,etf_name,theme_groups,eligibility,run_id,period,
       count(*) AS holdings_count, sum(weight_pct) AS stock_pct,
       CASE WHEN eligibility='포함' AND bool_and(valid_targets AND weight_pct IS NOT NULL AND weight_pct>=0)
             AND (sum(contribution_pp)>0 OR sum(unclassified_pp)=0) AND sum(contribution_pp)<=100
            THEN sum(contribution_pp) END AS purity_pct,
       CASE WHEN bool_and(weight_pct IS NOT NULL AND weight_pct>=0) THEN sum(unclassified_pp) END AS unclassified_pct
FROM financial.etf_purity_holdings
GROUP BY base_date,etf_code,etf_name,theme_groups,eligibility,run_id,period;
