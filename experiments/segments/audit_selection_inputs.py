"""Count tables and numbered options using the selector, without model calls."""
import json,sys,re
from hashlib import sha256
from concurrent.futures import ProcessPoolExecutor
from all_table_candidates import ROOT, OUT, guard
sys.addaudithook(guard)
from choose_filing_table import payload

def count(r):
    item=dict(code=r['code'],tables=0,options=0,size=0)
    if not (r['statement'].get('TQA') or 0)>0 or not r['candidates']:
        return item
    raw=(ROOT/r['code']/(r['receipt']+'.xml')).read_bytes()
    if sha256(raw).hexdigest()!=r['sha']:
        raise ValueError(r['code'])
    p=payload(r,raw.decode('utf-8-sig'))
    item.update(tables=len(p['tables']),options=len(p['options']),size=len(json.dumps(p,ensure_ascii=False)))
    return item

if __name__=='__main__':
    key=sys.argv[1]
    if not re.fullmatch('[a-f0-9]{64}',key):
        raise ValueError(key)
    raw=(OUT/key/'filings.jsonl').read_bytes()
    if sha256(raw).hexdigest()!=key:
        raise ValueError('input hash')
    with ProcessPoolExecutor(10) as pool:
        rows=list(pool.map(count,map(json.loads,raw.splitlines()),chunksize=6))
    data=json.dumps(rows,sort_keys=True).encode()
    digest=sha256(data).hexdigest()
    (OUT/key/('counts-'+digest+'.json')).write_bytes(data)
    print(digest)
