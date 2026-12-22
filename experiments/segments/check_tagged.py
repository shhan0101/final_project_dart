"""Offline DART-only check of the stage-one route and stage-two handoff."""
import sys
import selection_trial50 as trial
sys.addaudithook(trial.guard)
from pipeline_paths import BASELINE33, PIPELINE33
from batch33_start import one, save
from stage1 import build
from random30 import prepare
from tagged_segments import choose_tagged, tagged_parents
from detail_pilot import filing
from hashlib import sha256

def check(job):
    packet = build(job, tagged=True)
    p = packet['payload']
    row = dict(code=p['code'], receipt=p['receipt'], filing_sha=packet['sha'],
               scope=p['scope'], total=p['total_won'], company=p['company'])
    _, private = prepare(packet)
    hit = choose_tagged(packet, private, row)
    parts = []
    if hit:
        t = filing(row)[int(hit['table'][1:])]
        assert t.raw == hit['raw']
        parts, gap = tagged_parents(t, hit['tagged'], row['scope'], row['total'])
        assert sum(r['krw'] for r in parts) - row['total'] == gap
        assert [r['krw'] for r in parts] == [r['krw'] for r in hit['tagged']['items']]
    print(row['code'], len(packet['tags']['candidates']), [r['name'] for r in parts],
          len(packet['tags']['detail_facts']), flush=True)
    return dict(**row, **packet['tags'], parents=parts)

if __name__ == '__main__':
    jobs = one(BASELINE33, 'cohort')['cohort']
    config = dict(cohort=jobs, period='CFY2026dTQA', source='DART main XML', retries=0,
                  check='half unit per segment/adjustment plus half won', model=None,
                  scripts={p.name:sha256(p.read_bytes()).hexdigest() for p in
                           (trial.HERE / name for name in ('tagged_segments.py','check_tagged.py','stage1.py','detail_pilot.py'))})
    print(save(PIPELINE33/'tag_check', 'frozen', dict(config=config, results=list(map(check, jobs)))))
