"""Local-only 33-company review. Only frozen view and referenced originals."""
from pipeline_paths import DART_XML
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import unquote,urlsplit
from hashlib import sha256
import json,sys

PORT=18737
HERE=Path(__file__).resolve().parent
folder=HERE/'results/evaluation_only/all33-2c4817e7e7b7'
if '--groups' in sys.argv:
    PORT=18738
    folder=HERE/'results/evaluation_only/all38-48dc532687cb'
page=(folder/'index.html').read_text(encoding='utf8')
rows=json.JSONDecoder().raw_decode(page.split('const all=',1)[1])[0]
files={'/summary.csv':(folder/'summary.csv','text/csv; charset=utf-8',None)}
for row in rows:
    code=row['code']
    assert len(code)==6 and code.isalnum()
    for key,ext,typ in [('book','xlsx','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),('src','xml','application/xml; charset=utf-8')]:
        uri=row[key]
        path=Path(unquote(urlsplit(uri).path).lstrip('/')).resolve()
        if key=='book':
            assert path in [HERE/'results'/sub/(code+'.xlsx') for sub in ['epic_excel','epic_excel_kosdaq']]
        else:
            expected = DART_XML / code / (row['receipt'] + '.xml')
            if expected.resolve().parent != DART_XML / code:
                raise ValueError('Invalid receipt path')
            # Older frozen pages still contain the original archive URI.
            if path not in (expected, HERE.parents[1] / DART_XML.parent.name / 'main' / code / expected.name):
                raise ValueError('Unexpected XML URI')
            path = expected
        url='/source/'+code+'.'+ext
        files[url]=(path,typ,row['booksha' if key=='book' else 'sha'])
        page=page.replace(uri,url)
page=page.replace('id=xml>', 'id=xml target=_blank rel=noopener>').encode('utf8')

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get('Host')!=f'127.0.0.1:{PORT}':
            return self.send_error(404)
        if self.path=='/':
            data,typ=page,'text/html; charset=utf-8'
        elif self.path in files:
            path,typ,digest=files[self.path]
            data=path.read_bytes()
            if digest and sha256(data).hexdigest()!=digest:
                if path.suffix=='.xml':
                    data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n',3)
                if sha256(data).hexdigest()!=digest:
                    return self.send_error(409,'Source version changed')
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',typ)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        if self.path.endswith('.xml'):
            self.send_header('Content-Security-Policy',"default-src 'none'; sandbox")
        if self.path.endswith(('.xlsx','.csv')):
            self.send_header('Content-Disposition','attachment; filename="'+path.name+'"')
        self.end_headers()
        self.wfile.write(data)

if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',PORT),Handler) as server:
        server.serve_forever()
