"""Replay the 33 pinned DART inputs, without loading pipeline outputs."""
import sys
from . import script_hashes
from hashlib import sha256
from pathlib import Path

import report_period
from pipeline_paths import DART_XML, PIPELINE33


def main():
    if sys.argv[1:] not in ([], ['--live'], ['--sol'], ['--sol','--live'], ['--luna'], ['--luna','--live']):
        raise SystemExit('bench_batch33.py [--sol | --luna] [--live]')
    report_period.ACTIVE = report_period.make(2026, 'Q3')
    import selection_trial50 as trial
    trial.LIVE = '--live' in sys.argv
    src = PIPELINE33 / 'fresh33_other30_01'
    sol='--sol' in sys.argv
    luna='--luna' in sys.argv
    dest = PIPELINE33 / ('q3_batch_search33_luna01' if luna else 'q3_batch_search33_sol01' if sol else 'q3_batch_search33_02')
    cohort, = src.glob('cohort-*.json')
    packets = src / 'packets-0489f5b3e3add97421710b735009aadc535179c2215a629d70a82981c84b640a.json'

    def guard(event, args):
        if event == 'open' and isinstance(args[0], str):
            p = Path(args[0]).absolute()
            if p.is_relative_to(trial.BASE) and p not in (cohort, packets) and not p.is_relative_to(dest):
                raise PermissionError(p)
        trial.guard(event, args)

    sys.addaudithook(guard)
    from batch33_start import read, MODEL
    from .batch_search_supervisor import BatchSearchSession
    from . import revenue_supervisor as rs
    meta = read(cohort)
    rows = [p['revenue'] for p in read(packets)]
    if (meta['period'] != report_period.ACTIVE.context or meta['model'] != MODEL
            or meta['source'] != 'DART XML' or meta['prior_responses']
            or len(rows) != 33 or len({r['code'] for r in rows}) != 33):
        raise ValueError('unexpected input')
    for r, job in zip(rows, meta['cohort'], strict=True):
        xml = DART_XML / r['code'] / (r['receipt'] + '.xml')
        if (any(r[k] != job[k] for k in ('code', 'receipt'))
                or sha256(xml.read_bytes()).hexdigest() != r['filing_sha']
                or not r['total_source']['context'].startswith(meta['period'] + '_')):
            raise ValueError(r['code'])
    cfg = dict(cohort=meta['cohort'], period=meta['period'], source='DART XML',
               model=MODEL, rounds=4, token_budget=110000, retries=0, company_workers=5,
               check='half displayed unit per source cell', input_file=packets.name,
               prior_responses=False, arm='batch_search', initial_previews=32,
               extra_previews=16, max_tables=4,
               scripts=script_hashes())
    print('Verified', len(rows), cfg['period'], MODEL, flush=True)
    session=BatchSearchSession
    if sol or luna:
        from .segment_supervisor import SegmentSession
        session=SegmentSession
        cfg.update(arm='segment_first',supervisor_model='gpt-6-sol' if sol else MODEL,segment_attempt_limit=2)
    if trial.LIVE:
        rs.run(dest, cfg, rows, session_type=session)


if __name__ == '__main__':
    main()
