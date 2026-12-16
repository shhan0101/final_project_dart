"""Offline comparison after luna50.py. No API calls or changes to input files."""
from collections import Counter, defaultdict
from luna50 import ROOT, HERE, read, write
import json


def main():
    live=ROOT/'products_live'
    rules=ROOT/'rules'
    ref=read(HERE/'answer50/companies.csv')
    a,b=[{r['code']:r for r in read(folder/'company_summary.csv')} for folder in (rules,live)]
    assert len(a)==50 and a.keys()==b.keys()=={r['code'] for r in ref}
    details=read(live/'theme_results.csv')
    groups=defaultdict(list)
    for row in details:
        groups[row['code']].append(row)
    assert groups.keys()==a.keys()
    scores=[]
    for folder in (rules,live):
        per_firm=defaultdict(list)
        for row in read(folder/'revenue_check.csv'):
            per_firm[row['code']].append(row)
        scores.append(per_firm)
    comparison=[]
    for f in ref:
        k=f['code']
        old,new=[s[k] for s in scores]
        assert [(r['segment'],r['expected_krw']) for r in old]==[(r['segment'],r['expected_krw']) for r in new]
        hits=[sum(row['exact']=='True' for row in s) if s else None for s in (old,new)]
        states=sorted({r['state'] for r in groups[k]})
        comparison.append(dict(종목코드=k,기업명=f['company'],정답구분=f['status'],
            규칙추출부문수=a[k]['segments'],Luna포함추출부문수=b[k]['segments'],
            평가대상부문수=len(old),규칙일치수=hits[0],Luna포함일치수=hits[1],
            추출경로또는보류사유={'live':'Luna','xml_rule':'XML','xbrl':'XBRL'}.get(b[k]['extraction'],b[k]['extraction']),
            테마매칭상태=' / '.join(states),매칭부문수=b[k]['matched_segments'],테마=b[k]['themes']))
    write(live/'comparison50.csv',comparison)
    matched=[r for r in details if r['theme']]
    review=[]
    for row in matched:
        if row['theme']=='AI':
            review.append(dict(기업명=row['company'],사업부=row['segment'],판정=row['relation'],
                               검토항목='AI 제품·서비스 매출과 사내 AI 활용 구분',
                               원문근거=row['evidence'],판단이유=row['reason'],금액셀=row['cell_id']))
    if review:
        write(live/'ai_review.csv',review)
    if matched:
        write(live/'themes_only.csv',[dict(기업명=r['company'],종목코드=r['code'],사업부=r['segment'],테마=r['theme'],
            관련성={'direct':'직접','partial':'일부','indirect':'간접'}[r['relation']],
            이유=r['reason'],원문근거=r['evidence'],금액셀=r['cell_id']) for r in matched])
    stats={}
    for folder,label,s in zip((rules,live),('rules','luna'),scores):
        rows=read(folder/'segment_revenues.csv')
        firms=read(folder/'filings.csv')
        evaluated=[r for v in s.values() for r in v]
        assert len(evaluated)==147
        stats[label]=dict(extracted=sum(r['status']=='EXTRACTED' for r in firms),
            extracted_rows=len(rows),validated_rows=sum(r['status'] in ('SINGLE_SEGMENT','XML_ONLY','XBRL_MATCH') for r in rows),
            exact=sum(r['exact']=='True' for r in evaluated),
            matched_name=sum(bool(r['actual_krw']) for r in evaluated),
            all_reference_rows_found=sum(bool(v) and all(r['exact']=='True' for r in v) for v in s.values()))
    stats['themes']=dict(companies=len({r['code'] for r in matched}),segments=len({r['cell_id'] for r in matched}),
        links=len(matched),relations=Counter(r['relation'] for r in matched),
        by_theme=Counter(r['theme'] for r in matched),states=Counter(s for _,s in {(r['cell_id'] or r['code'],r['state']) for r in details}))
    stats['cache_entries']={k:len(list((live/'cache'/k).glob('*.json'))) for k in ('picker','theme')}
    result=json.dumps(stats,ensure_ascii=False,indent=2)
    (live/'comparison.json').write_text(result,encoding='utf8')
    print(result)


if __name__=='__main__':
    main()
