"""Paired offline test of v4 separate deduction only. Keep explicit DART rows."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import json


def compare(job):
    from etf_tag_scan import scan
    import revenue_route as rr
    f = scan(job)
    with patch.object(rr, 'final_adjustment', return_value=None):
        off = rr.plan(f)
    on = rr.plan(f)
    def brief(r):
        return dict(route=r['route'], table=r['table'], gap=r.get('gap'),
                    applied=r['discontinued']['applied'])
    review = on['discontinued']
    return dict(code=job['stock'], name=job['name'], receipt=f['receipt'], sha=f['sha'],
                source=review['source'], amount=review['signed'], eligible=bool(review['fallback']),
                off=brief(off), on=brief(on), changed=off['parents'] != on['parents'])


def main():
    from pipeline_paths import PIPELINE33
    root = PIPELINE33 / 'etf728_total_202609'
    def frozen(p):
        b = p.read_bytes()
        assert sha256(b).hexdigest() == p.stem.split('-')[-1]
        return json.loads(b)
    manifest = next(root.glob('verification-*.json'))
    codes = {r[0] for fn in frozen(manifest)['parts'] if not fn.startswith('test')
             for r in frozen(root / fn)['companies']}
    from etf_tag_scan import OUT, jobs, PERIOD
    work = [j for j in jobs() if j['stock'] in codes]
    assert len(codes) == len(work) == 708
    with ProcessPoolExecutor(6) as pool:
        rows = list(pool.map(compare, work, chunksize=3))
    print(Counter((r['off']['route'],r['on']['route']) for r in rows))
    print('eligible',sum(r['eligible'] for r in rows))
    for r in rows:
        if r['off'] != r['on'] or r['changed']:
            print(r)
    scripts = [Path(__file__).name, 'revenue_route.py', 'etf_tag_scan.py', 'etf_tag_report.py',
               'etf_tag_tables.py', 'discontinued_scan.py', 'discontinued_review.py']
    data = dict(period=PERIOD, manifest=manifest.name, model_calls=0, retries=0,
                toggle='revenue_route.final_adjustment only', rows=rows,
                scripts={s:sha256(Path(__file__).with_name(s).read_bytes()).hexdigest() for s in scripts})
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2).encode()
    path = OUT / 'discontinued' / ('v4paired-' + sha256(raw).hexdigest() + '.json')
    path.parent.mkdir(exist_ok=True, parents=True)
    if not path.exists():
        with path.open('xb') as file:
            file.write(raw)
    assert path.read_bytes() == raw
    print(path)


if __name__ == '__main__':
    main()
