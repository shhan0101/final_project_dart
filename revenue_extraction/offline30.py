"""Offline DART input checks only. Never read model calls or reviewer data."""
from report_period import ACTIVE as PERIOD_SPEC
import sys
from batch33_start import FIXED30, one, save, sample30
from detail_limits import parts_limit, total_scale
from detail_mcp import DetailLookup
from detail_pilot import original_bytes
from random30 import prepare
from revenue_route import check_handoff


def check_packet(job, packet):
    r = packet['revenue']
    code = r['code']
    p = packet['payload']
    if (any(job[k] != r[k] or p[k] != r[k] for k in ('code', 'receipt'))
            or job['name'] != r['company'] or packet['sha'] != r['filing_sha']
            or r['total'] != r['total_source']['amount'] or r['total'] <= 0
            or p['total_won'] != r['total'] or p['scope'] != r['scope']
            or not r['total_source']['context'].startswith(PERIOD_SPEC.context+'_')):
        raise ValueError(code)
    xml = original_bytes(r).decode('utf-8-sig')
    _, choices = prepare(packet)
    gap = limit = None
    if r['route'] == 'stage2':
        parts, gap = check_handoff(r, packet, xml)
        limit = parts_limit(total_scale(r), parts)
    elif r['route'] != 'stage1':
        raise ValueError(code)
    payload = dict(overview=p['overview'])
    auto = DetailLookup(r, live=False, mode='auto').selection_input(payload)
    full = DetailLookup(r, live=False, mode='full134').selection_input(payload)
    if '추가공시' in auto:
        raise ValueError('unexpected supplementary input')
    lengths = [len(s['text']) for s in full['추가공시']]
    return dict(code=code, name=job['name'], fixed=code in FIXED30,
                receipt=r['receipt'], scope=r['scope'], total=str(r['total']),
                currency=r['currency'], source=r['total_source'], route=r['route'],
                gap=gap, limit=limit, candidates=len(choices),
                section_chars=[len(p['overview'] or ''), *lengths],
                parts=[dict(name=v['name'], amount=str(v['krw']), adjustment=v['adjustment'],
                            table=v['table']) for v in r['parents']])


def verify_sample(dest):
    cfg = one(dest, 'cohort')
    selection = cfg['sample30']
    expected, _ = sample30([dict(code=c, route='stage1') for c in selection['eligible']])
    if [j['code'] for j in cfg['cohort']] != [e['code'] for e in expected]:
        raise ValueError('sample mismatch')
    rows = [check_packet(j, p) for j, p in zip(cfg['cohort'], one(dest, 'packets'), strict=True)]
    inputs = {tag: next(dest.glob(tag+'-*.json')).name for tag in ('cohort', 'packets')}
    return save(dest, 'preflight', dict(inputs=inputs, rows=rows, api_calls=0,
                input_tokens=0, output_tokens=0, mcp_savings=None, theme_run=False))


if __name__ == '__main__':
    import selection_trial50 as trial
    from batch33_start import folder
    trial.LIVE = False
    sys.addaudithook(trial.guard)
    print(verify_sample(folder()))
