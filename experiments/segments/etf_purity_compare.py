from theme_single_db import connect,Path,csv
from psycopg.rows import dict_row
codes={'445290':(34,'로봇'),'228810':(11,'게임/미디어')}
template=Path('etf_purity_396500.sql').read_text(encoding='utf8')
def check(db):
 db.row_factory=dict_row
 ret={}
 for code,(num,theme) in codes.items():
  rows=db.execute(f'select * from financial.etf_purity_{code}_holdings_v1 order by weight_pct desc').fetchall()
  summary=db.execute(f'select * from financial.etf_purity_{code}_v1').fetchall()
  assert len(summary)==1 and len(rows)==len({r['company_code'] for r in rows})==num
  assert all(r['tags']==r['segment_count'] and r['model_version'] and r['theme']==theme for r in rows)
  s=summary[0]
  assert 98<s['stock_pct']<=100 and abs(sum(s[k] for k in ['single_tag_pct','other_pct','uncovered_pct','residual_pct'])-100)<1e-7
  ret[code]=rows,summary
 return ret
with connect() as db:
 for code in codes:
  for statement in template.replace('396500',code).split(';'):
   if statement.strip():db.execute(statement)
 expected=check(db)
with connect() as db:
 db.execute('set transaction read only')
 actual=check(db)
 assert actual==expected
for code,(rows,summary) in actual.items():
 for name,data in zip(['holdings','summary'],[rows,summary]):
  with open('results/theme765/'+code+'_'+name+'.csv','w',encoding='utf-8-sig',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(data[0]))
   w.writeheader()
   w.writerows(data)
 print(code,[(k,round(float(v),5)) for k,v in summary[0].items() if k.endswith('_pct')])
 for r in rows:
  if r['direct_pp']+r['partial_pp'] or r['uncovered_pp']>.001: print(r['stock_name'],round(float(r['direct_pp']+r['partial_pp']),4),round(float(r['uncovered_pp']),4))
