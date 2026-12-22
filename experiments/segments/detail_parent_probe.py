"""Offline development probe: frozen selected raw table -> proposed parent cells."""
import sys
from collections import Counter
from hashlib import sha256
import re

from all_table_candidates import ROOT, TABLES, Table, SCALES, clean, guard
if __name__ == '__main__':
    sys.addaudithook(guard)
from run_table_only50 import DEST, pinned, save
from extract_selected import extract
from verify_selected import checked_output

RUN = 'b55aea687e069d8e910b29b12cc356f588cc14d020a4de0d9f4b330120661918'


def probe(row):
    raw = (ROOT / row['code'] / (row['receipt']+'.xml')).read_bytes()
    if sha256(raw).hexdigest() != row['filing_sha']:
        raise ValueError('filing digest')
    xml = raw.decode('utf-8-sig')
    index = int(row['table'][1:])
    match = next((m for i,m in enumerate(TABLES.finditer(xml),1) if i == index),None)
    if match and match[0] == row['raw']:
        start = match.start()
    elif xml.count(row['raw']) == 1:
        start = xml.index(row['raw'])
    else:
        return dict(route='review', reason='원문 위치 미확정')
    t = Table(index, row['raw'], '', clean(xml[max(0,start-800):start]), '')
    if 'ACONTEXT=' in t.raw:
        t.section = 'N'
    try:
        parsed = extract(t)
        result = checked_output(t, parsed['extracted'])
    except (ValueError, ArithmeticError, IndexError, KeyError) as error:
        return dict(route='review', reason=str(error))
    cells = result['verified_cells']
    audit = result['verification']
    if not cells:
        return dict(route='review', reason=audit['reason'] or audit['state'])
    gap = sum(c['krw'] for c in cells) - row['total']
    flags = []
    if abs(gap)*2 > len(cells)*SCALES[t.unit]:
        flags.append('전사액 불일치')
    if 'first' in row or (row.get('original_forced') and row.get('status') != 'reselected'):
        flags.append('강제 선택')
    for c in cells:
        meta = t.meta[c['value']]
        c.update(context=meta.get('ACONTEXT',''), concept=meta.get('ACODE',''))
        if not c['context'].startswith('CFY2026dTQA_'):
            flags.append('누적 기간 추가 확인')
        if not re.search(r'Revenue|Sales', c['concept'], re.I):
            flags.append('매출 지표 추가 확인')
    return dict(route='review' if flags else 'proposal', reason=list(dict.fromkeys(flags)),
                cells=cells, gap_won=gap, audit=audit, layout=parsed['layout'])


if __name__ == '__main__':
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser()
    parser.add_argument('--handoff', type=Path)
    args = parser.parse_args()
    source = RUN
    if args.handoff:
        path = args.handoff.resolve()
        source = path.stem.removeprefix('handoff-')
        if not path.is_relative_to(DEST.resolve()) or not re.fullmatch('[a-f0-9]{64}',source):
            raise ValueError('Invalid handoff')
        rows = pinned(path,source)['results']
    else:
        rows = pinned(DEST / f'frozen-{RUN}.json', RUN)['results']
    out = []
    for r in rows:
        if r.get('status') == 'unconfirmed':
            result = dict(route='find_segment_evidence', reason='사업부 근거 미확인')
        else:
            result = probe(r)
        out.append(dict(code=r['code'], table=r['table'], receipt=r['receipt'], scope=r['scope'],
                        filing_sha=r['filing_sha'], **result))
    print(Counter(x['route'] for x in out))
    print(Counter(str(x['reason']) for x in out))
    print(save(DEST, 'parent-probe', dict(run=source,period='CFY2026dTQA',retries=0,results=out)))
