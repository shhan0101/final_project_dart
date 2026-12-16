"""Show CJ C+D details alongside unfiltered quarterly FS-Q rows."""
from cj_cd import dest,w,code,read
from etf_key import load_workbook,sha
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import sys,json,csv
folder=dest.parent
def build():
    hk=read(w/'fsq.json')[code]
    assert sha(Path(hk['path']))==hk['sha']
    wb=load_workbook(hk['path'],read_only=True,data_only=True)
    q=list(wb['FS-Q'].values);wb.close()
    assert [(v.year,v.month)for v in q[6][55:58]]==[(2026,3),(2026,6),(2026,9)]
    h={}
    for i in [9,*range(12,22)]:
        vs=list(q[i-1][55:58])
        h[i]=dict(name=q[i-1][1],vs=vs,amt=round(sum(vs),3) if None not in vs else None)
    for _,v,i in hk['rows']:assert h[i]['amt']*1000000==v
    assert h[16]['vs']==h[17]['vs']
    rows=list(csv.DictReader((dest/'rows.csv').open(encoding='utf-8-sig')))
    parents=read(dest/'parents.json')
    for p in parents:
        p['items']=[x for x in rows if x['사업부']==p['사업부']]
        for x in p['items']:x['백만원']=int(x['백만원'])if x['백만원'] else None
        p['total']=sum(x['백만원'] or 0 for x in p['items'])
        assert p['총매출']-p['내부차감']==p['순매출']
    assert sum(len(p['items'])for p in parents)==len(rows)==26
    strict=read(w/'external/strict.json')[code]
    assert sum(p['총매출']for p in parents)+strict['parts'][-1]['gross'][1]//10**6-6792434==strict['total']//10**6
    model=dict(h=h,p=parents)
    html=Path('cj_side.html').read_text(encoding='utf8').replace('/*PAYLOAD*/',json.dumps(model,ensure_ascii=False).replace('<',r'\u003c'))
    from cj_matrix import matrix
    html=matrix(model,html,folder,strict)
    (folder/'compare.html').write_text(html,encoding='utf8')
    print((folder/'compare.html').resolve(),flush=True)
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path=self.path.split('?')[0]
        name={'/':'compare.html','/compare.html':'compare.html','/find_CJ.html':'find_CJ.html','/CJ.html':'CJ.html','/cd/rows.csv':'cd/rows.csv'}.get(path)
        if not name:return self.send_error(404)
        raw=(folder/name).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type',('text/csv' if name.endswith('.csv') else 'text/html')+'; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.send_header('Cache-Control','no-store')
        self.end_headers();self.wfile.write(raw)
if __name__=='__main__':
    if '--serve' in sys.argv:ThreadingHTTPServer(('127.0.0.1',8771),Handler).serve_forever()
    else:build()
