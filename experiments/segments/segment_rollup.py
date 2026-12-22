"""Read only the frozen ledger. Recompute all business sums, including unsplit rows."""
import csv,json,sys
from pathlib import Path
from theme_ledger import read_frozen


def rollup(ds):
    for d in ds:
        if not d['l']:
            yield dict(company=d['name'],code=d['c'],name='사업부 표 없음',kind='제외',parts=[])
            continue
        parents=d['audit']['parents']
        seen=set()
        for name,display,ref in d['l']:
            parts=d['themes'].get(name,[])
            rec=dict(company=d['name'],code=d['c'],name=name,display=display,ref=ref,parts=parts)
            if not display and not parts:
                yield dict(rec,kind='제외')
                continue
            ids={r['parent'] for r in parts}
            if not ids or ids & seen:raise ValueError((name,ids))
            seen.update(ids)
            base=sum(parents[i]['expected'] for i in ids)
            actual=sum(r['v'] for r in parts)
            if base<=0:raise ValueError(name)
            kind='독립 분리' if any(r['split'] for r in parts) else '동일명 합산' if len(ids)>1 else '상위액 유지'
            yield dict(rec,kind=kind,base=base,actual=actual,gap=actual-base,
                       basis=' / '.join(sorted({parents[i]['basis'] for i in ids})),
                       pct=100*abs(actual-base)/base,passed=abs(actual-base)*20<base)
        if seen!=set(range(len(parents))):raise ValueError(d['name'])


def export(path):
    rows=list(rollup(read_frozen(path)['companies']))
    rows.sort(key=lambda x:(x['kind']=='제외',-x.get('pct',0),x['company'],x['name']))
    out=path/'evaluation'
    out.mkdir(exist_ok=True)
    with (out/'all_segments.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.writer(f)
        w.writerow('회사 코드 사업부 유형 기준 상위액원 하위행수 하위합원 차액원 절대오차율퍼센트 판정 기존비교표표시액원 기존표와상위기준차이원 하위항목및근거'.split())
        for x in rows:
            w.writerow([x['company'],x['code'],x['name'],x['kind'],x.get('basis'),x.get('base'),len(x['parts']),x.get('actual'),
                        x.get('gap'),x.get('pct'),('통과' if x['passed'] else '검토') if 'passed' in x else '제외',x.get('display'),
                        x['display']-x['base'] if 'base'in x else None,
                        ' / '.join(f"{r['label']} {r['v']:,}원 ({r['ref']})" for r in x['parts'])])
    page=Path('segment_rollup.html').read_text(encoding='utf8')
    (out/'all_segments.html').write_text(page.replace('__ROWS__',json.dumps(rows,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf8')


if __name__=='__main__':export(Path(sys.argv[1]))
