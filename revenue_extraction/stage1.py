"""Stage 1 v1, 2026 Q3. Run from revenue_extraction. Offline by default."""
from pipeline_paths import EXPERIMENTS
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import selection_trial50 as trial

if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)

from all_table_candidates import ROOT, OUT, scan
from period_gate import statement
from random30 import run, save, prepare

MANIFEST = EXPERIMENTS/'stage1_replay.json'


def replay_manifest():
    data = MANIFEST.read_text(encoding='utf8').encode()
    if sha256(data).hexdigest() != '9e7cdde4c308c6168ba213e4749a0bca7264de7c043f5bc363c3345515631ebe':
        raise ValueError('Replay manifest changed')
    return json.loads(data)


def candidate_packet(market, code, name, receipt, digest, statement_data):
    row=scan((market,code,name,receipt,digest,statement_data))
    return trial.prepare((row,None))


def build(filing, *, tagged=False):
    code,n=filing['code'],filing['receipt']
    raw=(ROOT/code/(n+'.xml')).read_bytes()
    digest=sha256(raw).hexdigest()
    if filing.get('sha',digest)!=digest:
        raise ValueError('Filing changed: '+code)
    st=statement(code,n,include_precision=tagged)
    if not st.get('TQA') or st['TQA']<=0:
        raise ValueError('No positive cumulative revenue: '+code)
    packet=candidate_packet(filing['market'],code,filing['name'],n,digest,st)
    if tagged:
        from tagged_segments import inspect_tags
        packet['tags']=inspect_tags(raw.decode('utf-8-sig'),st['scope'],st['TQA'])
    if not prepare(packet)[1]:
        raise ValueError('No tables: '+code)
    return packet


def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--replay',action='store_true')
    mode.add_argument('--filing',nargs=3,metavar=('CODE','RECEIPT','COMPANY'))
    parser.add_argument('--live',action='store_true')
    args=parser.parse_args()
    if Path.cwd()!=trial.HERE:
        parser.error('Run from revenue_extraction')
    if args.replay:
        if args.live:
            parser.error('Replay is offline')
        manifest=replay_manifest()
        filings=manifest['filings']
        replay={c['key']:c for f in filings for c in f['calls']}
    else:
        code,n,name=args.filing
        if not (code.isalnum() and len(code)==6 and n.isdigit() and len(n)==14):
            parser.error('Invalid filing identifiers')
        filings=[dict(code=code,receipt=n,name=name,market='')]
        replay=None
    packets=[build(f,tagged=not args.replay) for f in filings]
    if not args.replay:
        from revenue_route import attach_routes
        attach_routes(packets)
    key=sha256(json.dumps(packets,ensure_ascii=False,indent=2).encode()).hexdigest()
    dest=OUT/'stage1_v1'/key[:16]
    packet_file=save(dest,'packets',packets)
    print(packet_file)
    if args.replay and packet_file.name!=manifest['packets']:
        raise ValueError('Rebuilt packets differ from original run')
    if args.live or args.replay:
        rows=run(dest,packets,replay)
        if args.replay:
            for f,r in zip(filings,rows,strict=True):
                if (r['table']!=f['table'] or sha256(r['raw'].encode()).hexdigest()!=f['selected_sha']
                        or r['calls']!=f['calls']):
                    raise ValueError('Replay mismatch: '+r['code'])
            print('Verified original table IDs and XML for',len(rows),'filings')


if __name__=='__main__':
    main()
