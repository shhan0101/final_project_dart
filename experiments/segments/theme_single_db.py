from pipeline_paths import LEGACY_INPUT
from theme50 import *
from dotenv import dotenv_values
import psycopg
def connect():
 return psycopg.connect(dotenv_values('../../.env',interpolate=False)['SUPABASE_DB_URL'],sslmode='require',connect_timeout=10)
if __name__=='__main__' and '--inspect' in sys.argv:
 try:
  with connect() as conn:
   conn.execute('SET TRANSACTION READ ONLY')
   for table in ['companies','dart_filings','company_financials','business_segments','segment_themes']:
    print(table,conn.execute('select count(*) from financial.'+table).fetchone())
   print(conn.execute("select model_version,count(*) from financial.segment_themes group by 1 limit 10").fetchall())
   print(conn.execute("select id,segment_name,segment_revenue from financial.business_segments where financial_id='EPIC-001040-2026-09' limit 3").fetchall())
 except psycopg.Error as exc:raise SystemExit(exc.sqlstate or 'connection error') from None

version='agent1-single-draft-v1-2026Q3'
def prepare():
 import openpyxl
 src=Path('results/supabase_etf_20261214')
 receipts={f['code']:f['receipt'] for f in sample}
 def subset(name):
  return [r for r in read(src/(name+'.csv')) if r['company_code'] in receipts and r.get('period','2026-09')=='2026-09']
 co,fil,fin=map(subset,['companies','dart_filings','company_financials'])
 assert len(co)==len(fin)==len(fil)==len(receipts)==50
 assert {x['company_code']:x['receipt_no'] for x in fil}==receipts
 assert {x['company_code'] for x in co}==set(receipts)
 for x in fin:
  x['receipt_no']=receipts[x['company_code']]
  assert x['source']=='EPIC' and x['sheet']=='FS-Q' and x['source_column']=='BF'
 hashes={r['receipt']:r['sha256'] for r in read('results/2026Q3/reports.csv')}
 seg=[];pred=[];report=[]
 for f in sample:
  code,n=f['code'],f['receipt']
  assert hashlib.sha256(LEGACY_INPUT.joinpath(n,n+'.xml').read_bytes()).hexdigest()==hashes[n]
  d=json.loads((out/'single'/(code+'.json')).read_text(encoding='utf8'))
  assert d['receipt']==n and d['code']==code and [x['source'] for x in d['rows']]==segs[code]
  blocks=parse(f)
  w=openpyxl.load_workbook('results/epic_excel/'+code+'.xlsx',read_only=True,data_only=True)
  cells=list(w['FS-Q'].iter_rows(max_row=max(int(r['source_cell'][2:]) for r in segs[code]),max_col=58,values_only=True))
  w.close()
  for x in d['rows']:
   r=x['source'];seg.append(r)
   values=cells[int(r['source_cell'][2:])-1]
   assert norm(str(values[1]))==norm(r['segment_name']) and round(values[57]*1e6)==int(r['segment_revenue'])
   assert len(x['themes'])==1 and r['segment_name']==x['name']
   t,rel,why,ids=x['themes'][0]
   assert t in themes and why and ((rel=='unknown' and t=='기타') or (rel in ('direct','partial') and ids))
   assert '기타' not in norm(x['name']) or t=='기타'
   assert all(blocks[k]==d['blocks'][k] for k in ids)
   ev='\n'.join('#'+k+' '+blocks[k][0]+'\n'+blocks[k][2] for k in dict.fromkeys(ids))
   evidence=f"에픽 {code} FS-Q {r['source_cell']} {x['name']}\nDART {n} II. 사업의 내용\n"+(ev or '공시 인용 없음. 매출 행 이름 기준')
   pred.append(dict(segment_id=r['id'],theme_name=t,relation=rel,reason=why,evidence=evidence,model_version=version))
   report.append(dict(company=f['company'],code=code,segment=x['name'],**pred[-1]))
 assert len(pred)==len({x['segment_id'] for x in pred})==177
 for name,items in [('matches',report),('segment_themes',pred)]:
  with (out/'single'/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as s:
   writer=csv.DictWriter(s,fieldnames=list(items[0]))
   writer.writeheader();writer.writerows(items)
 return dict(companies=co,dart_filings=fil,company_financials=fin,business_segments=seg,segment_themes=pred)

def verify(conn,expected):
 actual=conn.execute("""select t.segment_id,t.theme_name,t.relation,t.reason,t.evidence,t.model_version
 from financial.segment_themes t join financial.business_segments s on s.id=t.segment_id
 join financial.company_financials f on s.financial_id=f.id
 join financial.companies c on c.company_code=f.company_code
 join financial.dart_filings d on d.receipt_no=f.receipt_no and d.company_code=c.company_code
 where t.model_version=%s and f.period='2026-09'""",(version,)).fetchall()
 if sorted(actual)!=sorted(tuple(x.values()) for x in expected):raise ValueError('DB mismatch')
 print('Verified',len(actual),len(set(x[0] for x in actual)),collections.Counter(x[2] for x in actual))

if __name__=='__main__' and '--inspect' not in sys.argv:
 data=prepare()
 print({k:len(v) for k,v in data.items()})
 if '--upload' in sys.argv:
  try:
   with connect() as conn:
    conn.execute("set local lock_timeout='5s'")
    for table,records in data.items():
     cols=','.join(records[0])
     sql='insert into financial.'+table+' ('+cols+') values ('+','.join(['%s']*len(records[0]))+') on conflict do nothing'
     with conn.cursor() as cur:
      cur.executemany(sql,[tuple(v if v!='' else None for v in x.values()) for x in records])
      print(table,'inserted',cur.rowcount)
    verify(conn,data['segment_themes'])
   with connect() as conn:verify(conn,data['segment_themes'])
  except psycopg.Error as e:raise SystemExit((e.sqlstate,e.diag.message_primary)) from None
