"""Run locally with python theme50_server.py."""
import csv,io,json,sqlite3,webbrowser,sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from contextlib import closing
from urllib.parse import urlsplit

root=Path(__file__).resolve().parent
folder=root/'results/epic200/2026Q3/theme50'
page=folder/'index.html'
dataset=json.loads(page.read_text(encoding='utf8').split('const data=')[1].split('\nconst $')[0])
rows={r['source']['id']:(d,r) for d in dataset for r in d['rows']}
db=folder/'answer_key.sqlite'
def query(sql,args=()):
 with closing(sqlite3.connect(db,timeout=10)) as con,con:
  return con.execute(sql,args).fetchall()
query('CREATE TABLE IF NOT EXISTS answers(id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated TEXT NOT NULL)')
def answers():
 return {k:dict(json.loads(v),updated=t) for k,v,t in query('SELECT * FROM answers') if k in rows}
def key():
 for k,a in answers().items():
  if not a['labels']:continue
  d,r=rows[k]
  yield dict(segment_id=k,code=d['code'],company=d['company'],segment=r['name'],receipt=d['receipt'],**a)
class Handler(BaseHTTPRequestHandler):
 def send(self,data,mime='application/json',status=200,name=None):
  if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False).encode()
  self.send_response(status)
  self.send_header('Content-Type',mime+'; charset=utf-8')
  self.send_header('Content-Length',str(len(data)))
  self.send_header('Cache-Control','no-store')
  self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('X-Frame-Options','DENY')
  if name:self.send_header('Content-Disposition','attachment; filename="'+name+'"')
  self.end_headers()
  self.wfile.write(data)
 def do_GET(self):
  path=urlsplit(self.path).path
  if path in ('/','/index.html'):return self.send(page.read_bytes(),'text/html')
  if path=='/answers':return self.send(answers())
  if path=='/key.json':return self.send(list(key()),name='theme_answers.json')
  if path=='/key.csv':
   s=io.StringIO()
   w=csv.writer(s)
   w.writerow(['매출행 ID','종목코드','기업','매출행','공시 접수번호','정답 테마','투자 및 개발 정답','메모','수정시각 UTC'])
   for a in key():
    vals=[a['segment_id'],a['code'],a['company'],a['segment'],a['receipt'],' / '.join(a['labels']),a['investment'],a['note'],a['updated']]
    w.writerow(["'"+v if v.lstrip().startswith(('=','+','-','@')) else v for v in vals])
   return self.send(s.getvalue().encode('utf-8-sig'),'text/csv',name='theme_answers.csv')
  self.send_error(404)
 def do_POST(self):
  if self.path!='/answers' or self.headers.get('Origin')!=f'http://127.0.0.1:{self.server.server_port}' or self.headers.get('Content-Type')!='application/json':return self.send_error(403)
  try:
   length=int(self.headers.get('Content-Length','0'))
   if not 0<length<64000:raise ValueError
   a=json.loads(self.rfile.read(length))
   k=a['id']
   if k not in rows or not isinstance(a['labels'],list):raise ValueError
   v={field:a[field].strip() for field in ('investment','note')}
   v['labels']=list(dict.fromkeys(l.strip() for l in a['labels'] if l.strip()))
   if '해당 없음' in v['labels'] and len(v['labels'])>1:raise ValueError
   query("INSERT OR REPLACE INTO answers VALUES(?,?,datetime('now'))",(k,json.dumps(v,ensure_ascii=False)))
   self.send(v)
  except (KeyError,ValueError,TypeError,AttributeError):self.send_error(400)
if __name__=='__main__':
 try:
  server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
 except OSError:
  if '--open' in sys.argv:
   from urllib.request import urlopen
   with urlopen('http://127.0.0.1:8765/',timeout=2) as res:
    if res.read()==page.read_bytes():
     webbrowser.open('http://127.0.0.1:8765/')
     sys.exit(0)
  raise
 if '--open' in sys.argv:webbrowser.open('http://127.0.0.1:8765/')
 server.serve_forever()

