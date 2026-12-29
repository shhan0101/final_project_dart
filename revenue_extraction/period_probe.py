"""Fixed four-period DART regression. Use a fresh ID, one process per period."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

import report_period
from pipeline_paths import DART_ARCHIVE, DART_XML, PIPELINE33

INDEX = DART_ARCHIVE / 'xml_index.csv'
ROSTER = PIPELINE33 / 'cj_flow_v1' / 'cohort-e9f7fb7ada50f6c2faafd3649f80c2f6cef7b9784eb3993446324ed5bf6ff0bc.json'


def select(spec):
    raw = ROSTER.read_bytes()
    if sha256(raw).hexdigest() != ROSTER.stem.split('-')[1]:
        raise ValueError('roster hash')
    with INDEX.open(encoding='utf-8-sig') as f:
        rows = [r for r in csv.DictReader(f) if r['구분'] == '본문'
                and r['결산기'] == spec.end and r['종류'] == spec.kind]
    inputs = []
    for job in json.loads(raw)['cohort'][:10]:
        code = job['code']
        row, = [r for r in rows if r['종목코드'] == code]
        receipt = row['접수번호']
        if not re.fullmatch('[0-9A-Z]{6}', code) or not re.fullmatch('[0-9]{14}', receipt):
            raise ValueError('invalid DART ID')
        if row['경로'].replace(chr(92), '/') != f'main/{code}/{receipt}.xml':
            raise ValueError('index path mismatch')
        inputs.append(dict(stock=code, receipt=receipt, name=row['회사'], kind=spec.kind,
                           index_sha=row['SHA256'], facts=[], errors=[]))
    if len({j['stock'] for j in inputs}) != 10:
        raise ValueError('cohort mismatch')
    return inputs


def execute(args):
    report_period.ACTIVE = spec = report_period.PERIODS[args.period]
    if args.scan:
        from etf_tag_scan import scan
        from revenue_route import plan
        rows = []
        for job in json.load(sys.stdin):
            filing = scan(job)
            result = plan(filing)
            result['newline_only'] = filing.get('newline_only', False)
            rows.append(result)
        json.dump(rows, sys.stdout)
        return

    import selection_trial50 as trial
    trial.LIVE = args.live
    dest = PIPELINE33 / args.run

    def guard(event, values):
        if event == 'open' and isinstance(values[0], str):
            path = Path(values[0]).absolute()
            if path == INDEX and values[1] == 'r':
                return
            if path.is_relative_to(trial.BASE) and path != ROSTER and not path.is_relative_to(dest):
                raise PermissionError(path)
        trial.guard(event, values)

    sys.addaudithook(guard)
    from batch33_start import save, one, MODEL
    from revenue_route import etf_packet
    from random30 import run, SELECT, CHECK, RESELECT, FINAL
    from batch33_detail import main as detail
    from stage3 import run as integrate

    jobs = select(spec)
    raw = subprocess.check_output([sys.executable, '-B', '-X', 'utf8', __file__,
                                   args.run, args.period, '--scan'], input=json.dumps(jobs).encode())
    routes = json.loads(raw)
    for j, row in zip(jobs, routes, strict=True):
        if (row['code'], row['receipt']) != (j['stock'], j['receipt']):
            raise ValueError('filing mismatch')
        source = row.get('total_source') or {}
        print(spec.end, row['code'], row['route'], row['scope'], row['total'], source.get('context', '')[:12], flush=True)
        if not (row['total'] and row['total'] > 0 and source['context'].startswith(spec.context + '_')):
            raise ValueError('missing period revenue ' + j['stock'])
    if not args.live:
        return
    trial.pipeline_api_key()
    dest.mkdir()
    roster = [dict(code=j['stock'], name=j['name'], receipt=j['receipt'], index_sha=j['index_sha']) for j in jobs]
    cfg = dict(cohort=roster, period=spec.context, end=spec.end, kind=spec.kind, source='DART XML',
               model=MODEL, select=[SELECT,CHECK,RESELECT,FINAL], stage1_limit=7, other_limit=2,
               detail_per_segment=2, retry_other_percent=30, parent_only_percent=30, retries=0,
               check='half displayed unit per source cell', prior_responses=False,
               detail_input='auto', revenue_route='v4', subset='cj_flow_v1:first10',
               scripts={f.name:sha256(f.read_bytes()).hexdigest() for f in Path(__file__).parent.glob('*.py')})
    save(dest, 'cohort', cfg)
    packets = [etf_packet(row) for row in routes]
    if any(p['payload']['period'] != spec.context for p in packets):
        raise ValueError('period mismatch')
    save(dest, 'packets', packets)
    run(dest, one(dest, 'packets'))
    detail()
    for row in roster:
        integrate(dest, row['code'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('run')
    parser.add_argument('period', choices=report_period.PERIODS)
    parser.add_argument('--scan', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    if not re.fullmatch('[a-zA-Z0-9_-]+', args.run):
        parser.error('invalid run ID')
    execute(args)
