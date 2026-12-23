"""Fixed-cohort DART rebuild and new stage-one decisions; no reference imports."""
import sys
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
from classify33 import frozen_pairs, MODEL, save, pinned
from stage1 import build
from random30 import run, SELECT,CHECK,RESELECT,FINAL
from pipeline_paths import PIPELINE33
from revenue_route import attach_routes, etf_routes, etf_packet
import re, json, subprocess
from hashlib import sha256


def fresh_packets(jobs):
    from pipeline_paths import DART_XML
    inputs=[]
    for j in jobs:
        data=(DART_XML/j['code']/(j['receipt']+'.xml')).read_bytes()
        inputs.append(dict(stock=j['code'],name=j['name'],receipt=j['receipt'],
                           index_sha=sha256(data).hexdigest(),facts=[],errors=[],kind='분기'))
    raw=subprocess.check_output([sys.executable,'-B','-X','utf8',str(trial.HERE/'revenue_route.py')],
                                input=json.dumps(inputs).encode(),cwd=trial.HERE)
    packets=[]
    for j,r in zip(inputs,json.loads(raw),strict=True):
        if (r['code'],r['receipt'],r['filing_sha'])!=(j['stock'],j['receipt'],j['index_sha']):
            raise ValueError('filing mismatch')
        if r['currency'] not in ('KRW','USD','CNY') or (r['total'] or 0)<=0:
            raise ValueError('공시 통화 및 양수 매출 확인 필요 '+j['stock'])
        packets.append(etf_packet(r))
    return packets

def folder():
    name=sys.argv[1]
    if not re.fullmatch('[a-zA-Z0-9_-]+',name):
        raise ValueError(name)
    return PIPELINE33/name

def read(f):
    return pinned(f,f.stem.split('-')[-1])

def one(dest,tag):
    f,=dest.glob(tag+'-*.json')
    return read(f)

def start():
    dest=folder()
    etf='--etf' in sys.argv
    fresh='--fresh33' in sys.argv
    if fresh:
        if etf or dest.exists():
            raise ValueError('fresh33 requires a new run ID and no --etf')
        roster=read(PIPELINE33/'cj_flow_v1'/'cohort-e9f7fb7ada50f6c2faafd3649f80c2f6cef7b9784eb3993446324ed5bf6ff0bc.json')
        jobs=[{k:j[k] for k in ('code','receipt','market','name')} for j in roster['cohort']]
        assert len(jobs)==len({j['code'] for j in jobs})==33
    elif etf:
        all_rows=etf_routes()
        active=[r for r in all_rows if r['route'] in ('stage1','stage2')]
        jobs=[dict(code=r['code'],receipt=r['receipt'],market='ETF',name=r['company']) for r in active]
    else:
        jobs=[dict(code=r['code'],receipt=r['receipt'],market=p['market'],name=r['company'])
              for r,p in frozen_pairs()]
        assert len({j['code'] for j in jobs})==33
    cfg=dict(cohort=jobs,period='CFY2026dTQA',source='DART XML',model=MODEL,
        select=[SELECT,CHECK,RESELECT,FINAL],stage1_limit=7,other_limit=2,external_limit=0,
        detail_per_segment=2,retry_other_percent=30,other_basis='disclosed_plus_unallocated',
        parent_only_percent=30,subsidiary_limit=0,retries=0,check='independent rounding half unit per source cell',
        revenue_route='v4',detail_input='auto')
    if fresh:
        cfg.update(fresh33=True,candidate_search='stage1_scan_v1',
                   prior_responses=False)
    if etf:
        finance=[r for r in all_rows if r['route']=='finance']
        cfg['finance_codes']=[r['code'] for r in finance]
        cfg['candidate_search']='stage1_scan_v1'
        cfg['unavailable']=[r['code'] for r in all_rows if r['route']=='unavailable']
    existing=list(dest.glob('cohort-*.json'))
    if existing:
        previous=one(dest,'cohort')
        # Older B runs used the implicit default. Preserve their pinned manifest.
        if {'detail_input':'auto', **previous} != cfg:
            raise RuntimeError('use a new run ID')
        cfg=previous
    path=save(dest,'cohort',cfg)
    if etf:save(dest,'finance',finance)
    if len(list(dest.glob('cohort-*.json')))!=1:
        raise RuntimeError('use a new run ID')
    if not list(dest.glob('packets-*.json')):
        if fresh:
            packets=fresh_packets(jobs)
        elif etf:
            packets=[etf_packet(r) for r in active]
        else:
            packets=[build(j,tagged=True) for j in jobs]
            attach_routes(packets)
        save(dest,'packets',packets)
    if trial.LIVE:
        run(dest,one(dest,'packets'))

if __name__=='__main__':
    start()
