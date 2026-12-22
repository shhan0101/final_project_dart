"""Project only the frozen CJ-flow run and its DART sources. No LLM calls."""
from pipeline_paths import BASELINE33, DETAIL_CSV
import csv
import hashlib
import sys
import selection_trial50 as trial
sys.addaudithook(trial.guard)
from freeze_display33 import pinned, prepare_bytes, original_bytes, projections, Grid, Table, amount, SCALES, flat, re

RUN = 'd30e41eb65442474a21bd40278c733251d28025bd3016c5d98d41ebd1ea75ea4'
root = BASELINE33
source, = root.glob('*/frozen-' + RUN + '.json')
packet, = root.glob('packets-*.json')
records = pinned(source, RUN)['results']
packets = pinned(packet, packet.stem.split('-')[-1])
rows = []


def reference_rows(raw, unit, total):
    g = Grid(Table(0, raw, '', '', ''))
    end, col = [(y, x) for y in g.rows for x in g.cols
                if (v := amount(g.val(g.at(y, x)), unit)) is not None
                and abs(v-total)*2 <= SCALES[unit]][-1]
    candidates = []
    for y in range(1, end):
        key = g.at(y, col)
        value = amount(g.val(key), unit)
        labels = [g.val(k) for k in g.left(y, col) if re.search('[가-힣a-zA-Z]', g.val(k))]
        if value is not None and labels and not any('합계' in s for s in labels):
            candidates.append((labels, value, key))
    subs = any('소계' in labels for labels, _, _ in candidates)
    for labels, value, key in candidates:
        if not subs or '소계' in labels or any('조정' in s for s in labels):
            yield ' / '.join(s for s in labels if s != '소계'), value, key


def emit(kind, status, table, cell, **data):
    rows.append(dict(row_id=len(rows)+1, **common, row_kind=kind, status=status,
                     source_table=table, source_cell=cell, **data))


for r, p in zip(records, packets, strict=True):
    if r.get('currency','KRW')!='KRW' or r.get('route')=='finance':
        raise ValueError('원화 매출 전용 내보내기 대상 아님')
    assert r['filing_sha'] == p['sha'] and r['code'] == p['payload']['code']
    assert p['payload']['period'] == 'CFY2026dTQA'
    xml = original_bytes(r)
    common = dict(stock_code=r['code'], company=r['company'], period='2026Q3_YTD',
                  scope=r['scope'], receipt=r['receipt'], initial_level=r['initial'],
                  final_level=r['level'], selected_table=r['final_table'],
                  company_total_krw=r['total'], filing_sha256=r['filing_sha'], run_sha256=RUN)
    if r['level'] == 'SEGMENT':
        common['gap_krw'] = sum(a['krw'] for a in r['parents']) - r['total']
        for a in r['parents']:
            d = next((z for z in r['details'] if z['parent'] == a), {})
            basis = r['basis']['segments'].get(a['value'], {})
            extra = {}
            for key in ('internal', 'external'):
                b = basis.get(key)
                if b:
                    extra[key+'_krw'] = b['krw']
                    extra[key+'_ref'] = b['table']+':'+b['cell']
            status = d.get('status', '조정' if a['adjustment'] else '비양수')
            emit('adjustment' if a['adjustment'] else 'segment', status, a['table'], a['value'],
                 segment=a['name'], segment_revenue_krw=a['krw'], source_unit=a['unit'],
                 unallocated_krw=d.get('unallocated'), **extra)
            for c in d.get('children', []):
                emit('detail', status, c['table'], c['value'], segment=a['name'],
                     item=c['name'], detail_revenue_krw=c['krw'], source_unit=c['unit'])
    else:
        _, view = prepare_bytes(p, xml)
        tid, raw, items = next(q for q in view.values() if q[0] == r['final_table'])
        assert raw == r['final_raw']
        if 'rows' in items[0]:
            parts, unit, note = projections(raw, items, r['total'])
            common['gap_krw'] = sum(x[1] for x in parts) - r['total']
            adj = {q['cell'] for it in items for q in it['rows'] if q['adj']}
            for name, value, cells, _, _ in parts:
                prefix, sep, item = name.rpartition(' / ')
                adjustment = all(k in adj for k in cells.split(', '))
                emit('adjustment' if adjustment else 'product', '선택표 투영', tid, cells,
                     segment=prefix or None, item=item, source_unit=unit,
                     **{('adjustment_krw' if adjustment else 'detail_revenue_krw'):value})
        else:
            unit, = items[0]['units']
            for name, value, cell in reference_rows(raw, unit, r['total']):
                emit('review', '합산 제외', tid, cell, item=name, reference_krw=value, source_unit=unit)
    for a in r['affiliate'].get('rows', []):
        assert a['group_external'] is None
        emit('affiliate', '그룹 외부매출 미확인', *a['ref'].split(':', 1), segment=a['parent'],
             affiliate=a['owner'], item=a['label'], role=a['role'], reference_krw=a['krw'])

assert len({x['stock_code'] for x in rows}) == len(records) == 33
out = DETAIL_CSV.parent
out.mkdir(exist_ok=True)
path = DETAIL_CSV
with path.open('w', encoding='utf-8-sig', newline='') as stream:
    writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for x in rows for k in x)))
    writer.writeheader()
    writer.writerows(rows)
print(hashlib.sha256(path.read_bytes()).hexdigest(), len(rows), writer.fieldnames)
for k in sorted({x['row_kind'] for x in rows}):
    sub = [x for x in rows if x['row_kind']==k]
    print(k, len(sub), len({x['stock_code'] for x in sub}), [x.get('item') for x in sub][:14])
