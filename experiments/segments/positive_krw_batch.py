"""Offline 2026 Q3 cohort from the DART-only all-market audit, before fallback rules.

Run from experiments/segments. This entry point never starts a model or an agent.
"""
import csv
import io
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from etf_tag_scan import OUT, ROOT, PERIOD, read, scan, sha
from revenue_route import plan, check_handoff

AUDIT = OUT / 'all_market_audit_202609'
BASE = AUDIT / 'all_2662.csv'
BASE_HASH = '2dff716b48509ab5f864812cd0ac2cfdad58df73ba51ddfc5df8e77f41c7c36b'
SCRIPTS = ('positive_krw_batch', 'etf_tag_scan', 'etf_tag_report', 'etf_tag_tables',
           'table_search50', 'revenue_route', 'discontinued_scan', 'discontinued_review',
           'axis828_reconcile', 'stage1_axes', 'verify_selected', 'extract_selected')


def hold_reason(row):
    if row['진단'] != '기존 채택':
        if row['원인'] in ('영업수익에 GrossProfit', '외화'):
            return '신규 예외 30개사'
        return row['진단']
    if row['기존 통화'] != 'KRW':
        return '기존 외화'
    if not row['기존 전사금액']:
        return '전사 미확보'
    if int(row['기존 전사금액']) <= 0:
        return '전사 매출 0 이하'
    return ''


def reconcile_company(row):
    code, receipt = row['종목코드'], row['접수번호']
    job = dict(stock=code, name=row['회사'], receipt=receipt, kind='분기',
               index_sha=row['본문 SHA256'], facts=[], errors=[])
    filing = scan(job)
    if filing['sha'] != row['본문 SHA256']:
        raise ValueError(f'Changed XML for {code}')
    result = plan(filing)
    ref = result.get('total_source', {})
    if (result['currency'] != 'KRW' or result['scope'] != row['범위']
            or result['total'] != int(row['기존 전사금액'])
            or ref.get('code') != row['근거 태그']
            or f"{ref.get('table')}:{ref.get('cell')}" != row['근거 위치']):
        raise ValueError(f'Changed revenue evidence for {code}')
    if result['route'] == 'stage2':
        xml = (ROOT / 'main' / code / (receipt+'.xml')).read_bytes().decode('utf-8-sig')
        check_handoff(result, dict(revenue=result), xml)
    elif result['route'] != 'stage1':
        raise ValueError(f'Unexpected route for {code}')
    result['market'] = row['시장']
    result['period_start'] = row['기간시작']
    return result


def csv_bytes(rows):
    buf = io.StringIO(newline='')
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode('utf-8-sig')


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()


def main():
    if sha(BASE.read_bytes()) != BASE_HASH:
        raise ValueError('Changed DART cohort')
    universe = read(BASE)
    active, held = [], []
    for row in universe:
        reason = hold_reason(row)
        if reason:
            held.append(dict(row, 보류구분=reason))
        else:
            active.append(row)
    if len(universe) != 2662 or len({r['종목코드'] for r in universe}) != len(universe):
        raise ValueError('Incomplete or duplicate cohort')
    config = dict(period=PERIOD, baseline=BASE_HASH, currency='KRW', selection='기존 채택, 양수',
                  tolerance='half of each displayed unit including the statement total',
                  source='DART XML', retries=0, agent_calls=0, model_calls=0,
                  scripts={n:sha(Path(n+'.py').read_bytes()) for n in SCRIPTS})
    dest = AUDIT / ('positive_krw_' + sha(encode(config))[:12])
    dest.mkdir(exist_ok=True)
    hashes = {}

    def freeze(name, data):
        f = dest / name
        if not f.exists():
            with f.open('xb') as fp:
                fp.write(data)
        if f.read_bytes() != data:
            raise ValueError(f'Changed output {name}')
        hashes[name] = sha(data)

    print(dest, len(active), len(held), flush=True)
    freeze('config.json', encode(config))
    freeze('held.csv', csv_bytes(held))
    freeze('eligible.csv', csv_bytes(active))
    queues = {'stage1':[], 'stage2':[]}
    summary = []
    with ProcessPoolExecutor(10) as pool:
        for row, result in zip(active, pool.map(reconcile_company, active, chunksize=3), strict=True):
            route = result['route']
            queues[route].append(result)
            ps = result['parents']
            summary.append(dict(row, 다음경로='2차 대기' if ps else '1차 대기',
                                사유=result.get('reason','원문 셀 및 합계 검산 통과'),
                                사업부표=result.get('table'),
                                사업부합계원=sum(p['krw'] for p in ps if not p['adjustment']) if ps else None,
                                조정합계원=sum(p['krw'] for p in ps if p['adjustment']) if ps else None,
                                차이원=result.get('gap')))
            if len(summary) % 300 == 0:
                print(len(summary), flush=True)
    freeze('checked.csv', csv_bytes(summary))
    for route, entries in queues.items():
        freeze(route+'.jsonl', b''.join(encode(r)+b'\n' for r in entries))
    counts = dict(eligible=len(active), held=len(held), reasons=Counter(r['보류구분'] for r in held),
                  routes={k:len(v) for k,v in queues.items()})
    freeze('manifest.json', encode(dict(counts=counts, sha256=hashes)))
    print(counts)


if __name__ == '__main__':
    main()
