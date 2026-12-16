from theme_single_db import connect,Path
from psycopg.rows import dict_row
import csv
def check(db):
 db.row_factory=dict_row
 rows=db.execute('select * from financial.etf_purity_396500_holdings_v1 order by weight_pct desc').fetchall()
 summary=db.execute('select * from financial.etf_purity_396500_v1').fetchall()
 assert len(summary)==1 and len(rows)==len({r['company_code'] for r in rows})==10
 assert all(r['tags']==r['segment_count'] and r['model_version'] and r['theme']=='반도체' for r in rows)
 s=summary[0]
 assert s['stock_pct']==99 and abs(sum(s[k] for k in ['single_tag_pct','other_pct','uncovered_pct','residual_pct'])-100)<1e-7
 return rows,summary
with connect() as db:
 for statement in Path('etf_purity_396500.sql').read_text(encoding='utf8').split(';'):
  if statement.strip():db.execute(statement)
 expected=check(db)
with connect() as db:
 db.execute('set transaction read only')
 actual=check(db)
 assert actual==expected
for name,data in zip(['holdings','summary'],actual):
 with open('results/theme765/396500_'+name+'.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]))
  w.writeheader()
  w.writerows(data)
print(actual[1])
for r in actual[0]:
 print(r['stock_name'],*[round(float(r[k]),5) for k in ('weight_pct','direct_pp','partial_pp','uncovered_pp')])
