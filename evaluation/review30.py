"""Serve only a verified offline snapshot. Review notes stay in the browser."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'revenue_extraction'))
from pipeline_paths import PIPELINE33, PROJECT_ROOT, RESULTS


ASSIGNMENTS = {
    '한석희':'001040 005930 000660 340450 389030 002960 294570 278280 043150 123330'.split(),
    '박예원':'036930 008930 010060 034020 225570 002790 036620 014820 058610'.split(),
    '윤준기':'036810 007310 455900 399720 039560 484810 006650 002450 001820'.split(),
}


def split_review(snapshot):
    lookup={r['code']:r for r in snapshot['rows'] if r['gap'] is not None}
    codes=sum(ASSIGNMENTS.values(),[])
    if len(set(codes))!=len(codes) or set(codes)!=set(lookup):
        raise ValueError('review assignments mismatch')
    pages={}
    links=[]
    for i,(name,assigned) in enumerate(ASSIGNMENTS.items(),1):
        rows=[lookup[c] for c in assigned]
        data=dict(reviewer=name,rows=rows,digest=snapshot['digest'],previous=snapshot['previous'],
                  usage={},comparison={c:snapshot['comparison'][c] for c in assigned if c in snapshot['comparison']})
        pages[f'/{i}']=template(data)
        links.append(f'<a href="/{i}">{name}　{len(rows)}개사　→</a>')
    pages['/']=('''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>DART 매출 검토 · 담당자 선택</title><style>
    body{background:#f3f6f8;color:#152e3c;font:16px/1.6 "Malgun Gothic",sans-serif;margin:10vh auto;padding:20px;max-width:510px}
    a{display:block;padding:20px;margin:14px 0;background:white;border:1px solid #ced9df;border-radius:12px;color:#115949;font-weight:bold;text-decoration:none}
    a:hover{border-color:#115949;background:#e1f4ef}</style>
    <b>2026.09 누적 · 28개사</b><h1>DART 매출 검토</h1><p>본인 이름을 선택하세요. 검토 기록은 담당자별로 이 브라우저에 저장됩니다.</p>'''
    +''.join(links)+'</html>').encode()
    return pages


def render(run,live=False):
    if not re.fullmatch('[a-zA-Z0-9_-]+', run):
        raise ValueError('invalid run')
    if live:
        from live_review import load_live
        snapshot = load_live(PIPELINE33 / run)
        if (PIPELINE33 / run / 'final_themes').is_dir():
            from epic_review import compare
            snapshot['comparison']=compare(RESULTS/'epic_etf_20261214.sqlite',snapshot['rows'])
        for path in (PROJECT_ROOT/'outputs'/run).glob('mcp-delta-*.json'):
            raw=path.read_bytes()
            if path.stem.endswith(hashlib.sha256(raw).hexdigest()):
                delta=json.loads(raw)
                if any((PIPELINE33/run).glob('config-*/'+delta['source'])):
                    snapshot['savings']=sum(r['saved'] for r in delta['rows'])
        print(snapshot['usage'],flush=True)
        if run=='eval30_live_s42_v1':
            return split_review(snapshot)
        return template(snapshot)
    path, = (PIPELINE33 / run).glob('preflight-*.json')
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if path.stem != 'preflight-' + digest:
        raise ValueError('snapshot hash mismatch')
    data = json.loads(raw)
    for tag in ('cohort', 'packets'):
        source, = path.parent.glob(tag + '-*.json')
        if (source.name != data['inputs'][tag] or
                source.stem != tag + '-' + hashlib.sha256(source.read_bytes()).hexdigest()):
            raise ValueError(tag)
    return template(dict(rows=data['rows'], digest=digest))


def template(snapshot):
    payload = json.dumps(snapshot).replace('<', r'\u003c')
    return (HERE / 'review30.html').read_text(encoding='utf8').replace('__SNAPSHOT__', payload).encode()


class Review(BaseHTTPRequestHandler):
    def do_GET(self):
        page=self.server.pages.get(self.path)
        if page is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(page)))
        self.end_headers()
        self.wfile.write(page)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('--export', action='store_true')
    parser.add_argument('--results', action='store_true')
    args = parser.parse_args()
    page = render(args.run,args.results)
    pages=page if isinstance(page,dict) else {'/':page}
    if args.export:
        out = PROJECT_ROOT / 'outputs' / args.run / 'review.html'
        out.parent.mkdir(exist_ok=True, parents=True)
        if len(pages)>1:
            for i,name in enumerate(ASSIGNMENTS,1):
                target=out.with_name(name+'.html')
                target.write_bytes(pages[f'/{i}'])
                print(target)
        else:
            out.write_bytes(page)
            print(out)
    else:
        port = 8789 if args.results else 8788
        with ThreadingHTTPServer(('127.0.0.1', port), Review) as server:
            server.pages = pages
            print(f'http://127.0.0.1:{port}/', flush=True)
            server.serve_forever()
