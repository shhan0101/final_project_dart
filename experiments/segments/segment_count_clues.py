"""DART only, same verified filings, one pass. Text clues are not classifications."""
import json, re, sys
from hashlib import sha256
from html import unescape
from concurrent.futures import ProcessPoolExecutor
from all_table_candidates import ROOT, OUT, guard
from segment_axis_audit import SINGLE
RUN='7440a7fdb0f285fe44a46a2f55ff3bd8b0946433cabf5cad4aab749e2e399cf2'
MULTI=re.compile(r'(?:(?<!\d)(?:[2-9]|[1-9]\d)개(?:의)?|두개(?:의)?|세개(?:의)?|복수의)(?:보고대상|보고영업|보고|영업|사업)?부문|(?:보고|영업|사업)부문(?:은|이|을|으로)?(?:총)?(?:[2-9]|[1-9]\d)개')
def inspect(job):
    c,n,h,state=job
    clues={'single':[],'multi':[]}
    if state!='탐색':
        return c,clues
    raw=(ROOT/c/(n+'.xml')).read_bytes()
    assert sha256(raw).hexdigest()==h
    for i,b in enumerate(raw.split(b'\n'),1):
        if b'\xeb\xb6\x80' not in b:
            continue
        s=''.join(unescape(re.sub('<[^>]*>','',b.decode('utf-8-sig'))).split())
        if '부문' not in s:
            continue
        for key,pat in [('single',SINGLE),('multi',MULTI)]:
            for m in pat.finditer(s):
                if m[0].startswith('1개') and m.start() and s[m.start()-1].isdigit():
                    continue
                if m[0].endswith('하나') and s[m.end():].startswith('의') and '각각' in s[max(0,m.start()-15):m.start()]:
                    continue
                clues[key].append([i,s[max(0,m.start()-45):m.end()+65]])
    return c,clues

if __name__=='__main__':
    sys.addaudithook(guard)
    raw=(OUT/RUN/'filings.jsonl').read_bytes()
    assert sha256(raw).hexdigest()==RUN
    jobs=[(r['code'],r['receipt'],r['sha'],r['state']) for r in map(json.loads,raw.splitlines())]
    with ProcessPoolExecutor(10) as pool:
        records=dict(pool.map(inspect,jobs,chunksize=6))
    data=json.dumps(dict(run=RUN,script=sha256(open(__file__,'rb').read()).hexdigest(),records=records),ensure_ascii=False).encode()
    key=sha256(data).hexdigest()
    (OUT/RUN/('clues-'+key+'.json')).write_bytes(data)
    print(key)
