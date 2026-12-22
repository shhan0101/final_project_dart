"""Read only a frozen run. Write benchmark snapshots and grading only to evaluation_only."""
from pipeline_paths import DART_XML
from pathlib import Path
import sys,hashlib,json,re,io,threading
from decimal import Decimal
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import openpyxl
from evaluate_table_only50 import table
HERE=Path(__file__).resolve().parent
BASE=HERE/'results'
PORT=18743

def read(path):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=path.stem.split('-')[-1]:
        raise ValueError('file hash mismatch')
    return json.loads(raw)

def render(raw):
    return table(re.sub(r'<([가-힣][가-힣 ]*)>',r'&lt;\1&gt;',raw))

def prepare(f):
    frozen=read(f)
    cfg=read(f.parent.parent/frozen['settings'])
    rows=frozen['results']
    assert [x['code'] for x in rows]==[j['code'] for j in cfg['cohort']['cohort']] and len(rows)==33
    folder=BASE/'evaluation_only'/('pipeline33-'+f.stem[7:23])
    folder.mkdir(exist_ok=True,parents=True)
    files={}
    data=[]
    for x in rows:
        code=x['code']
        assert re.fullmatch('[0-9A-Z]{6}',code)
        xml=DART_XML/code/(x['receipt']+'.xml')
        assert hashlib.sha256(xml.read_bytes()).hexdigest()==x['filing_sha']
        files['/'+code+'.xml']=xml
        book,=BASE.glob('epic_excel*/'+code+'.xlsx')
        buf=book.read_bytes()
        wb=openpyxl.load_workbook(io.BytesIO(buf),read_only=True,data_only=True)
        assert str(wb['Cover']['D9'].value).removeprefix('A')==code
        q=list(wb['FS-Q'].iter_rows(max_row=100,max_col=58,values_only=True))
        wb.close()
        assert '백만원' in q[6][1] and [str(a)[:7] for a in q[6][55:58]]==['2026-03','2026-06','2026-09']
        assert q[8][1] in ('매출액','영업수익')
        refs=[]
        for n,r in enumerate(q[8:],9):
            if r[1]=='매출총이익':
                break
            if not r[1] or n==10:
                continue
            values=r[55:58]
            total=round(sum(Decimal(str(a))*1000000 for a in values)) if all(type(a) in (int,float) for a in values) else None
            refs.append(dict(n=n,name=r[1],values=values,total=total))
        else:
            raise ValueError(code)
        files['/'+code+'.xlsx']=book
        x['ref']=refs
        x['booksha']=hashlib.sha256(buf).hexdigest()
        x['raw']=render(x['raw'])
        x['final_raw']=render(x['final_raw']) if x['table']!=x['final_table'] else ''
        x['count']=len(x.pop('first_calls'))+len(x.pop('calls'))
        data.append(x)
    payload=json.dumps(dict(hash=f.stem[7:],rows=data),ensure_ascii=False).encode()
    (folder/'review.json').write_bytes(payload)
    return folder,files,payload

def serve(f):
    folder,files,payload=prepare(f)
    lock=threading.Lock()
    score=folder/'ratings.json'
    codes={p[1:7] for p in files}
    def ratings():
        return json.loads(score.read_text('utf8')) if score.exists() else {}
    host=f'127.0.0.1:{PORT}'
    class Handler(BaseHTTPRequestHandler):
        def send(self,data,typ='application/json; charset=utf-8'):
            self.send_response(200)
            self.send_header('Content-Type',typ)
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(data)))
            if self.path in files:
                self.send_header('Content-Disposition','attachment; filename="'+self.path[1:]+'"')
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if self.headers.get('Host')!=host:
                return self.send_error(403)
            if self.path=='/':
                return self.send((HERE/'pipeline33.html').read_bytes(),'text/html; charset=utf-8')
            if self.path=='/data':
                return self.send(payload)
            if self.path=='/ratings':
                with lock:
                    return self.send(json.dumps(ratings()).encode())
            if self.path in files:
                return self.send(files[self.path].read_bytes(),'application/octet-stream')
            self.send_error(404)
        def do_POST(self):
            if (self.path!='/ratings' or self.headers.get('Host')!=host or
                self.headers.get('Origin')!='http://'+host or self.headers.get('Content-Type')!='application/json'):
                return self.send_error(403)
            try:
                n=int(self.headers.get('Content-Length','0'))
                assert 0<n<20000
                d=json.loads(self.rfile.read(n))
                assert d['code'] in codes and d['hash']==f.stem[7:]
                assert d['field'] in ['first','second','extra','memo']
                value=d['value']
                assert type(value)==str and (len(value)<=2000 if d['field']=='memo' else value in ['','yes','no'])
            except Exception:
                return self.send_error(400)
            with lock:
                obj=ratings()
                obj.setdefault(d['code'],{})[d['field']]=value
                tmp=score.with_suffix('.tmp')
                tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
                tmp.replace(score)
            self.send(b'{}')
    print('http://'+host,folder,flush=True)
    ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()

if __name__=='__main__':
    serve(Path(sys.argv[1]).resolve())
