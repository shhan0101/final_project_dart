"""Run the frozen 50 with two Luna adapters. The scoring file is opened only after inference."""
import argparse
import csv
import hashlib
import json
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import collect as c
from prototype import build

ROOT = c.out/'luna50'
MODEL = 'gpt-6-luna'


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as stream:
        return list(csv.DictReader(stream))


def write(path, data):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f, list(data[0]))
        writer.writeheader()
        writer.writerows(data)


def cached(call, schema, cache):
    cache.mkdir(exist_ok=True,parents=True)
    def invoke(payload):
        key=hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        path=cache/(key+'.json')
        if path.exists():
            return schema.model_validate_json(path.read_text(encoding='utf8'))
        result=call(payload)
        tmp=path.with_suffix('.tmp')
        tmp.write_text(result.model_dump_json(),encoding='utf8')
        tmp.replace(path)
        return result
    return invoke


def validated_agent(agent, failures):
    def invoke(payload):
        request=payload
        for attempt in range(2):
            try:
                result=agent(request)
                c.match_company(lambda _:result,payload)
                return result
            except ValueError as exc:
                request=dict(payload,validation_error=str(exc)[:150])
        failures[payload['receipt']]='테마 응답 검증 실패'
        return c.CompanyThemes(segments=[c.Assignment(cell_id=r['cell_id'],matches=[]) for r in payload['segments']])
    return invoke


def basis_check(expected, actual):
    """Separate amount equality from comparable accounting bases."""
    if not actual:
        return 'missing'
    if expected in ('business','field','single','reported') or actual == 'reported':
        return 'review'
    normalized = 'including_intersegment' if expected == 'gross' else expected
    return 'match' if normalized == actual else 'mismatch'


def report(folder, live, failures):
    files=read(folder/'filings.csv')
    if len(files)!=50 or {r['receipt'] for r in files}!={r['receipt'] for r in read(HERE/'answer50/sample.csv')}:
        raise ValueError('표본 불일치')
    predictions=defaultdict(list)
    for r in read(folder/'segment_revenues.csv'):
        predictions[r['receipt']].append(r)
    matches=defaultdict(list)
    for r in read(folder/'theme_revenue.csv'):
        matches[r['cell_id']].append(r)
    details=[]; summary=[]
    for f in files:
        n=f['receipt']
        segments=predictions[n]
        base=dict(code=f['code'],company=f['company'],receipt=n)
        route=f['reason']
        if not segments and route.startswith('규칙'):
            xml=(c.BASE.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_text(encoding='utf-8-sig')
            if not c.locate(xml,'ifrs-full_Revenue')[2]:
                route='후보 표 없음'
            elif not live:
                route='Agent 1 대기'
        tags=set()
        for r in segments or [{}]:
            links=matches[r['cell_id']] if r else []
            if not r:
                state='매출 미확정'
            elif r['status'] not in ('XML_ONLY','XBRL_MATCH','SINGLE_SEGMENT'):
                state='금액 검증 보류'
            elif not live:
                state='Luna 미실행'
            else:
                state=failures.get(n,'매칭' if links else '근거 부족')
            for m in links or [{}]:
                if m:tags.add(m['theme'])
                details.append(dict(**base,segment=r.get('segment'),cell_id=r.get('cell_id'),state=state,
                                    theme=m.get('theme'),relation=m.get('relation'),evidence=m.get('evidence'),
                                    reason=m.get('reason') if r else route,model=MODEL if live and state in ('매칭','근거 부족','테마 응답 검증 실패') else ''))
        summary.append(dict(**base,extraction=route,segments=len(segments),
                            matched_segments=sum(bool(matches[r['cell_id']]) for r in segments),
                            themes=' | '.join(sorted(tags)),error=failures.get(n,'')))
    write(folder/'theme_results.csv',details)
    write(folder/'company_summary.csv',summary)
    # Strict name and amount comparisons are diagnostic. Do not join themes to reference rows.
    scores=[]
    for ref in read(HERE/'answer50/scoring.csv'):
        candidates=[r for r in predictions[ref['receipt']] if r['status'] in ('XML_ONLY','XBRL_MATCH','SINGLE_SEGMENT')
                    and (r['basis']=='net_interest')==(ref['metric']=='순이자손익')
                    and (c.compact(r['segment'])==c.compact(ref['segment']) or
                         (ref['basis']=='single' and r['status']=='SINGLE_SEGMENT'))]
        hit=candidates[0] if len(candidates)==1 else {}
        same=bool(hit and hit['amount_krw']==ref['amount_krw'])
        scores.append(dict(company=ref['company'],code=ref['code'],segment=ref['segment'],metric=ref['metric'],
                           expected_basis=ref['basis'],expected_krw=ref['amount_krw'],actual_basis=hit.get('basis'),
                           actual_krw=hit.get('amount_krw'),exact=same,
                           basis_check=basis_check(ref['basis'],hit.get('basis'))))
    write(folder/'revenue_check.csv',scores)
    print(folder,'exact name/amount',sum(r['exact'] for r in scores),'/',len(scores),
          'theme links',sum(len(v) for v in matches.values()))


def main(live):
    folder=ROOT/('products_live' if live else 'rules')
    folder.mkdir(exist_ok=True,parents=True)
    sample=read(HERE/'answer50/sample.csv')
    if len(sample)!=50 or len({r['receipt'] for r in sample})!=50:
        raise ValueError('Expected 50 distinct filings')
    picker=agent=None
    failures={}
    if live:
        from dotenv import dotenv_values
        env=dotenv_values(c.BASE.parents[1]/'.env')
        if not env.get('OPENAI_API_KEY'):
            raise SystemExit('OPENAI_API_KEY 누락. 외부 요청 없음.')
        if any(env.get(k)!=MODEL for k in ('LLM_MODEL','THEME_MODEL')):
            raise SystemExit('두 모델 모두 gpt-6-luna로 지정하세요.')
        picker=cached(c.openai_picker(),c.Plan,ROOT/'live'/'cache'/'picker')
        agent=validated_agent(cached(c.openai_themes(),c.CompanyThemes,folder/'cache'/'theme'),failures)
    dbfile=folder/'segments.sqlite'
    with closing(sqlite3.connect(dbfile)) as db:
        c.collect_batch(db,folder,c.read_json('themes.json'),*c.read_xbrl(sample),{},picker,{},MODEL,True,agent,frozenset(),sample)
        with db:
            for n,reason in failures.items():
                db.execute("UPDATE review_queue SET reason=? WHERE receipt=? AND stage='theme'",(reason,n))
        if failures:
            write(folder/'review_queue.csv',[dict(zip(('receipt','stage','target','reason'),r)) for r in db.execute('SELECT * FROM review_queue')])
    report(folder,live,failures)
    if live:build(dbfile,True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--live',action='store_true',help='Run paid Luna calls on the frozen cohort')
    main(cli.parse_args().live)
