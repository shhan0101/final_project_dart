"""Offline KOSDAQ extension to the frozen KOSPI Q3 2026 statement run."""
from pipeline_paths import DART_ARCHIVE
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv, hashlib, json, os, sys

HERE = Path(__file__).resolve().parent
ROOT = DART_ARCHIVE
MEMBERS = HERE/'results/kosdaq_members.csv'
INDEX = ROOT/'xml_index.csv'
OUT = HERE/'results/dart_q3_statement'
def guard(event, args):
    if event.startswith('socket.'):
        raise PermissionError(event)
    if event != 'open' or not isinstance(args[0], str):
        return
    p = Path(os.path.abspath(args[0]))
    if p in (MEMBERS, INDEX) or p.is_relative_to(OUT):
        return
    if p.is_relative_to(ROOT/'main') and p.suffix == '.xml':
        return
    if p.is_relative_to(HERE/'results') or p.suffix.lower() not in ('.py','.pyc','.pyd','.dll','.zip'):
        raise PermissionError(p)

sys.addaudithook(guard)
from period_gate import statement
from q3_detail import supplement

def extract(job):
    code,name,src = job
    r = dict(code=code,name=name,receipt='',st={},status='본문 없음')
    if src is None:
        return r
    n = src['접수번호']
    p = ROOT/'main'/code/(n+'.xml')
    assert p == (ROOT/src['경로']).resolve()
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    r.update(receipt=n,sha=digest,status='해시 불일치')
    if digest == src['SHA256']:
        r.update(st=supplement(code,n,statement(code,n),ROOT/'main'),status='')
    return r

def read(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

if __name__ == '__main__':
    universe = {r['code']:r['name'] for r in read(MEMBERS)}
    assert len(universe)==1835
    latest = {}
    for row in read(INDEX):
        c = row['종목코드']
        if c in universe and (row['결산기'],row['종류'],row['구분'])==('2026.09','분기','본문'):
            if row['접수번호']>latest.get(c,{}).get('접수번호','') and (ROOT/row['경로']).is_file():
                latest[c]=row
    jobs = [(c,name,latest.get(c)) for c,name in sorted(universe.items())]
    with ProcessPoolExecutor(5) as pool:
        data = list(pool.map(extract,jobs,chunksize=5))
    payload = dict(settings='2026.09 Q3 KOSDAQ latest receipt, statement+supplement, retries=0',
                   hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
                       (MEMBERS,INDEX,Path(__file__),HERE/'period_gate.py',HERE/'q3_detail.py')},rows=data)
    raw = json.dumps(payload,ensure_ascii=False,sort_keys=True).encode()
    OUT.mkdir(exist_ok=True)
    dest = OUT/(hashlib.sha256(raw).hexdigest()+'.json')
    if not dest.exists():
        dest.write_bytes(raw)
    assert dest.read_bytes()==raw
    print(dest)
