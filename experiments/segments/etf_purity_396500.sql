CREATE VIEW financial.etf_purity_396500_holdings_v1 WITH (security_invoker=true) AS
WITH joined AS (
 SELECT h.base_date,h.etf_code,h.etf_name,h.company_code,h.stock_name,h."weight%"::numeric AS weight_pct,
 e.theme_groups AS theme,a.model_version,a.source_period,f.revenue AS company_revenue,
 count(s.id) AS segment_count,count(t.segment_id) AS tags,
 sum(s.segment_revenue) AS segment_total,
 sum(s.segment_revenue) FILTER(WHERE t.theme_name=e.theme_groups AND t.relation='direct') AS direct_sales,
 sum(s.segment_revenue) FILTER(WHERE t.theme_name=e.theme_groups AND t.relation='partial') AS partial_sales
 FROM public.etf_holding h JOIN public.theme_etf e USING(etf_code,base_date)
 LEFT JOIN financial.etf_theme_scope a ON a.company_code=h.company_code AND a.target_period='2026-09'
   AND a.model_version='agent1-single-draft-v1-2026Q3'
 LEFT JOIN financial.company_financials f ON f.id=a.financial_id
 LEFT JOIN financial.business_segments s ON s.financial_id=f.id AND s.segment_type='segment'
 LEFT JOIN financial.segment_themes t ON t.segment_id=s.id AND t.model_version=a.model_version
 WHERE h.etf_code='396500' AND h.base_date=DATE '2026-12-14'
 GROUP BY 1,2,3,4,5,6,7,8,9,10
), base AS (
 SELECT *, CASE WHEN segment_total>0 AND tags=segment_count THEN greatest(company_revenue,segment_total) END AS denominator
 FROM joined
)
SELECT *,coalesce(direct_sales/denominator,0)*weight_pct AS direct_pp,
 coalesce(partial_sales/denominator,0)*weight_pct AS partial_pp,
 (1-coalesce(segment_total/denominator,0))*weight_pct AS uncovered_pp
FROM base;

CREATE VIEW financial.etf_purity_396500_v1 WITH (security_invoker=true) AS
SELECT base_date,etf_code,etf_name,theme,model_version,count(*) AS stocks,
 sum(weight_pct) AS stock_pct,100-sum(weight_pct) AS residual_pct,
 sum(direct_pp) AS direct_pct,sum(partial_pp) AS partial_pct,
 sum(direct_pp+partial_pp) AS single_tag_pct,
 sum(uncovered_pp) AS uncovered_pct,
 sum(weight_pct-direct_pp-partial_pp-uncovered_pp) AS other_pct,
 100*sum(direct_pp+partial_pp)/nullif(sum(weight_pct),0) AS stock_only_pct
FROM financial.etf_purity_396500_holdings_v1
GROUP BY 1,2,3,4,5;
