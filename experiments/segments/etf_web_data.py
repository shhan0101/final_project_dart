from theme_single_db import connect,Path,json,collections,read
from psycopg.rows import dict_row
base=Path('results/theme765')
with connect() as db:
 db.execute('set transaction isolation level repeatable read read only')
 db.row_factory=dict_row
 etfs=db.execute("""select e.etf_code code,e.etf_name name,e.theme_groups theme,e."주식종목수" n,e."주식비중합%" w,h.company_code c,h.stock_name stock,h."weight%" weight from public.theme_etf e left join public.etf_holding h using(etf_code,base_date) where e.base_date='2026-12-14' order by e.etf_code,h."weight%" desc""").fetchall()
 segments=db.execute("""select a.company_code c, a.company_theme fixed,a.source_period period,a.period_basis basis,f.revenue rev,s.segment_name label,s.segment_revenue sales,t.theme_name tag,t.relation rel,t.reason reason from financial.etf_theme_scope a left join financial.company_financials f on a.financial_id=f.id left join financial.business_segments s on s.financial_id=f.id left join financial.segment_themes t on t.segment_id=s.id and t.model_version=a.model_version where a.target_period='2026-09' and a.model_version='agent1-single-draft-v1-2026Q3' order by 1,s.segment_revenue desc""").fetchall()
(base/'etf_snapshot.json').write_text(json.dumps([etfs,segments],ensure_ascii=False,default=float),encoding='utf8')
print(len(etfs),len(segments),len(set(x['code'] for x in etfs)),len(set(x['c'] for x in etfs)),sum(not x['c'] for x in etfs),sum(x['weight']<0 for x in etfs if x['weight']))

