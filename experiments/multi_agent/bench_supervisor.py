"""Paired DART-only 2026 H1 regression. Each arm runs in an isolated process."""
import sys
from . import script_hashes
from pathlib import Path
from hashlib import sha256
import re
import report_period
from pipeline_paths import PIPELINE33

CODES = ('001040','005930','000660','112290','298020')
SPEC = report_period.PERIODS['h1']
ROUNDS = 4
TOKEN_BUDGET = 110000


def main():
    run, arm = sys.argv[1:3]
    if not re.fullmatch('[A-Za-z0-9_-]+',run) or arm not in ('inputs','baseline','supervisor'):
        raise SystemExit('bench_supervisor.py RUN_ID inputs|baseline|supervisor [--live]')
    report_period.ACTIVE = SPEC
    import selection_trial50 as trial
    from period_probe import ROSTER
    src = PIPELINE33/(run+'_inputs')
    dest = PIPELINE33/(run+'_'+arm+('_v4' if arm=='supervisor' else ''))
    trial.LIVE = '--live' in sys.argv and arm != 'inputs'

    def guard(event, args):
        if event=='open' and isinstance(args[0],str):
            p = Path(args[0]).absolute()
            if p.is_relative_to(trial.BASE) and not (p.is_relative_to(dest) or
                    p.is_relative_to(src) or (arm=='inputs' and p==ROSTER)):
                raise PermissionError(p)
        trial.guard(event,args)
    sys.addaudithook(guard)
    from batch33_start import save, one, read, fresh_packets, MODEL
    if arm=='inputs':
        roster={j['code']:j for j in read(ROSTER)['cohort']}
        selected=report_period.filings(SPEC,set(CODES))
        jobs=[dict(code=c,name=roster[c]['name'],market=roster[c]['market'],**selected[c]) for c in CODES]
        packets=fresh_packets(jobs)
        for p in packets:
            r=p['revenue']
            print(r['company'],r['route'],r['scope'],r['total'],r['currency'],r['table'],
                  [(a['name'],a['krw']) for a in r['parents']])
        dest.mkdir()
        save(dest,'cohort',dict(cohort=jobs,source='DART XML',period=SPEC.context,model=MODEL,
             arms=['baseline','supervisor'],rounds=ROUNDS,token_budget=TOKEN_BUDGET,
             check='half displayed unit per source cell',retries=0))
        print(save(dest,'packets',packets))
        return
    cfg=one(src,'cohort')
    packets=one(src,'packets')
    if (cfg['period']!=SPEC.context or cfg['model']!=MODEL or cfg['rounds']!=ROUNDS or
        cfg['token_budget']!=TOKEN_BUDGET or tuple(j['code'] for j in cfg['cohort'])!=CODES):
        raise ValueError('plan mismatch')
    for p,j in zip(packets,cfg['cohort'],strict=True):
        r=p['revenue']
        if (r['code'],r['receipt'],p['payload']['period'])!=(j['code'],j['receipt'],SPEC.context):
            raise ValueError('source mismatch')
    if not trial.LIVE:
        raise SystemExit('Use --live for model calls')
    trial.pipeline_api_key()
    sys.argv[1]=dest.name
    cfg.update(input_file=next(src.glob('packets-*.json')).name,arm=arm,prior_responses=False,
               scripts=script_hashes())
    if arm=='baseline':
        from random30 import run as first, SELECT,CHECK,RESELECT,FINAL
        from batch33_detail import main as detail
        from stage3 import run as integrate
        cfg.update(select=[SELECT,CHECK,RESELECT,FINAL],stage1_limit=7,other_limit=2,
                   detail_per_segment=2,retry_other_percent=30,parent_only_percent=30,
                   revenue_route='v4',detail_input='auto',fresh33=True)
        dest.mkdir()
        save(dest,'cohort',cfg)
        save(dest,'packets',packets)
        first(dest,packets)
        detail()
        for code in CODES:
            integrate(dest,code,True)
    else:
        from .revenue_supervisor import run
        run(dest,cfg,[p['revenue'] for p in packets])


if __name__=='__main__':
    main()
