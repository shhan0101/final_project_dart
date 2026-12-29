"""Fixed-cohort DART rebuild and new stage-one decisions; no reference imports."""
import sys
import selection_trial50 as trial
import report_period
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
import random

FIXED30=('001040','005930','000660')

def sample30(rows):
    by_code={r['code']:r for r in rows}
    if len(by_code)!=len(rows):
        raise ValueError('duplicate ETF stock')
    eligible=sorted(k for k,r in by_code.items() if r['route'] in ('stage1','stage2'))
    if not set(FIXED30)<=set(eligible):
        raise ValueError('required company unavailable')
    draw=random.Random(42).sample([k for k in eligible if k not in FIXED30],27)
    return [by_code[k] for k in (*FIXED30,*draw)],dict(
        seed=42,fixed=list(FIXED30),random=draw,eligible=eligible,population=len(rows),
        offline_only=True)


def fresh_packets(jobs):
    from pipeline_paths import DART_XML
    inputs=[]
    for j in jobs:
        digest=j.get('index_sha') or sha256((DART_XML/j['code']/(j['receipt']+'.xml')).read_bytes()).hexdigest()
        inputs.append(dict(stock=j['code'],name=j['name'],receipt=j['receipt'],
                           index_sha=digest,facts=[],errors=[],kind=report_period.ACTIVE.kind))
    raw=subprocess.check_output([sys.executable,'-B','-X','utf8',str(trial.HERE/'revenue_route.py')],
                                input=json.dumps(inputs).encode(),cwd=trial.HERE,env=report_period.scan_env())
    packets=[]
    for j,r in zip(inputs,json.loads(raw),strict=True):
        if (r['code'],r['receipt'])!=(j['stock'],j['receipt']) or not r.get('filing_sha'):
            raise ValueError('filing mismatch')
        if r['currency'] not in ('KRW','USD','CNY') or (r['total'] or 0)<=0:
            raise ValueError('공시 통화 및 양수 매출 확인 필요 '+j['stock'])
        if not r['total_source']['context'].startswith(report_period.ACTIVE.context+'_'):
            raise ValueError('전사 매출 기간 불일치')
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

def live30(source):
    if not trial.LIVE or not re.fullmatch('[a-zA-Z0-9_-]+',source):
        raise ValueError('expected offline sample ID')
    src=PIPELINE33/source
    dest=folder()
    pre=one(src,'preflight')
    cfg=one(src,'cohort')
    packets=one(src,'packets')
    for tag in ('cohort','packets'):
        f,=src.glob(tag+'-*.json')
        if pre['inputs'][tag]!=f.name:
            raise ValueError('changed source')
    from offline30 import check_packet
    selection=cfg['sample30']
    expected,_=sample30([dict(code=c,route='stage1') for c in selection['eligible']])
    if (not selection['offline_only'] or cfg['detail_input']!='auto' or cfg['model']!=MODEL
        or [r['code'] for r in expected]!=[j['code'] for j in cfg['cohort']]
        or [check_packet(j,p) for j,p in zip(cfg['cohort'],packets,strict=True)]!=pre['rows']):
        raise ValueError('offline input mismatch')
    trial.pipeline_api_key()
    dest.mkdir()
    save(dest,'cohort',dict(cfg,sample30=dict(selection,offline_only=False),
         source_preflight=next(src.glob('preflight-*.json')).name,prior_responses=False))
    save(dest,'packets',packets)
    run(dest,packets)

def start():
    dest=folder()
    etf='--etf' in sys.argv
    fresh='--fresh33' in sys.argv
    sample='--sample30' in sys.argv
    if sample and (not etf or fresh or trial.LIVE or dest.exists()):
        raise ValueError('sample30 requires --etf, offline mode and a new run ID')
    if fresh:
        if etf or dest.exists():
            raise ValueError('fresh33 requires a new run ID and no --etf')
        roster=read(PIPELINE33/'cj_flow_v1'/'cohort-e9f7fb7ada50f6c2faafd3649f80c2f6cef7b9784eb3993446324ed5bf6ff0bc.json')
        jobs=[{k:j[k] for k in ('code','receipt','market','name')} for j in roster['cohort']]
        assert len(jobs)==len({j['code'] for j in jobs})==33
        if '--first10' in sys.argv:
            jobs=jobs[:10]
        codes={j['code'] for j in jobs}
        selected=report_period.filings(report_period.ACTIVE,codes)
        if codes-selected.keys():
            raise ValueError(f'{report_period.ACTIVE.end} 공시 없음 {sorted(codes-selected.keys())}')
        for job in jobs:
            job.update(selected[job['code']])
    elif etf:
        snapshot=one(dest,'holdings') if list(dest.glob('holdings-*.json')) else None
        if snapshot:
            if not list(dest.glob('routes-*.json')):
                save(dest,'routes',dict(holdings=next(dest.glob('holdings-*.json')).name,
                     period=report_period.ACTIVE.context,rows=etf_routes(snapshot['companies'])))
            routes=one(dest,'routes')
            if routes['holdings']!=next(dest.glob('holdings-*.json')).name or routes['period']!=report_period.ACTIVE.context:
                raise ValueError('snapshot or period changed')
            all_rows=routes['rows']
        else:
            all_rows=etf_routes()
        active=[r for r in all_rows if r['route'] in ('stage1','stage2')]
        if sample:
            active,selection=sample30(all_rows)
            all_rows=active
        jobs=[dict(code=r['code'],receipt=r['receipt'],market='ETF',name=r['company']) for r in active]
    else:
        jobs=[dict(code=r['code'],receipt=r['receipt'],market=p['market'],name=r['company'])
              for r,p in frozen_pairs()]
        assert len({j['code'] for j in jobs})==33
    cfg=dict(cohort=jobs,period=report_period.ACTIVE.context,source='DART XML',model=MODEL,
        select=[SELECT,CHECK,RESELECT,FINAL],stage1_limit=7,other_limit=2,external_limit=0,
        detail_per_segment=2,retry_other_percent=30,other_basis='disclosed_plus_unallocated',
        parent_only_percent=30,subsidiary_limit=0,retries=0,check='independent rounding half unit per source cell',
        revenue_route='v4',detail_input='auto')
    if sample:
        cfg['sample30']=selection
    if fresh:
        cfg.update(fresh33=True,candidate_search='stage1_scan_v1',
                   prior_responses=False)
        if '--first10' in sys.argv:
            cfg['subset']='cj_flow_v1:first10'
    if etf:
        if snapshot:
            cfg.update(holdings=routes['holdings'],base_date=snapshot['day'],routes=next(dest.glob('routes-*.json')).name)
        finance=[r for r in all_rows if r['route']=='finance']
        cfg['finance_codes']=[r['code'] for r in finance]
        if finance:
            cfg['finance_source']='finance-'+sha256(json.dumps(finance,ensure_ascii=False,indent=2).encode()).hexdigest()+'.json'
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
