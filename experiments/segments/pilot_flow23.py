"""DART-only regression of the current ETF path on a fixed set of 23 issuers."""
import sys, json, subprocess, time
from pathlib import Path
from hashlib import sha256

CODES = """001040 005930 180640 002380 098070 003620 023160 298040 009540 000990
097950 003490 002710 336370 373220 078340 008930 015760 033780 100590
263750 299030 000660""".split()

def routes():
    from etf_tag_scan import jobs
    from reporting_routes import population, route
    roster = {j['stock']:j for j in jobs()}
    by_code = {a['종목코드']:a for a in population() if a['ETF']=='Y'}
    assert len(set(CODES))==len(CODES)==23 and set(by_code)==set(roster)
    rows = [route(by_code[c]) for c in CODES]
    assert all(r['code']==c and r['receipt']==roster[c]['receipt'] and
               r['route'] in ('stage1','stage2') for r,c in zip(rows,CODES,strict=True))
    json.dump(rows,sys.stdout,ensure_ascii=False)

def main():
    import selection_trial50 as trial
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
    from batch33_start import folder,one,save,MODEL,SELECT,CHECK,RESELECT,FINAL,run,etf_packet
    import batch33_detail,stage3
    from concurrent.futures import ThreadPoolExecutor
    dest=folder()
    if dest.name!='flow23_python_01':
        raise ValueError('fixed run ID required')
    if not dest.exists():
        raw=subprocess.check_output([sys.executable,'-B','-X','utf8',__file__,'--routes'])
        rows=json.loads(raw)
        jobs=[dict(code=r['code'],receipt=r['receipt'],market='ETF',name=r['company']) for r in rows]
        cfg=dict(cohort=jobs,period='CFY2026dTQA',source='DART XML',model=MODEL,
                 select=[SELECT,CHECK,RESELECT,FINAL],stage1_limit=7,other_limit=2,external_limit=0,
                 detail_per_segment=2,retry_other_percent=30,other_basis='disclosed_plus_unallocated',
                 parent_only_percent=30,subsidiary_limit=0,retries=0,check='independent rounding half unit per source cell',
                 revenue_route='v4',candidate_search='stage1_scan_v1',finance_codes=[],unavailable=[],
                 scripts={n:sha256((trial.HERE/n).read_bytes()).hexdigest() for n in
                     ('pilot_flow23.py','revenue_route.py','reporting_routes.py','discontinued_review.py',
                      'discontinued_scan.py','etf_tag_report.py','etf_tag_tables.py','etf_tag_scan.py')})
        packets=[etf_packet(r) for r in rows]
        save(dest,'cohort',cfg)
        save(dest,'packets',packets)
    assert [j['code'] for j in one(dest,'cohort')['cohort']]==CODES
    packets=one(dest,'packets')
    print('prepared',len(packets),flush=True)
    if not trial.LIVE:return
    start=time.monotonic()
    if not list(dest.glob('reviewed-*.json')):
        run(dest,packets)
    print('stage1 elapsed',time.monotonic()-start,flush=True)
    if not list(dest.glob('config-*/frozen-*.json')):
        batch33_detail.main()
    print('stage2 elapsed',time.monotonic()-start,flush=True)
    with ThreadPoolExecutor(4) as pool:
        futures={c:pool.submit(stage3.run,dest,c,False) for c in CODES}
        for c,future in futures.items():
            try:
                future.result()
            except Exception as exc:
                print('integration error',c,type(exc).__name__,str(exc)[:150],flush=True)
    print('total seconds',time.monotonic()-start,flush=True)

if __name__=='__main__':
    routes() if sys.argv[1:]==['--routes'] else main()
