"""KOSPI 2026 Q3, paired comparison at constant parent definitions."""
from code765 import root,read,save,sys
from collections import Counter
from pathlib import Path
import csv,re
w=root/sys.argv[1];dest=w/'segment_scan'
u=read(w/'universe.json');before=read(w/'subsegments/result.json')
opts=read(dest/'candidates.json')
old=read(root/'code765_q9uj_cql/manifest.json')
previous=read(root/'q3_segment_review/subsegments/result.json')
def write(file,cols,rows):
    with (dest/file).open('w',encoding='utf-8-sig',newline='') as f:
        wr=csv.writer(f);wr.writerow(cols.split());wr.writerows(rows)
def ok(z):return z['status'] in ['동일 표 검산','다른 표 검산']
def eligible(z):
    if z['parent'].strip() in ('연결','별도','연결기준','별도기준'):return False
    return True
def quality(z):
    names=[re.sub(r'\s','',x['name']) for x in z.get('children',[])]
    if names and all(re.match('국내|해외|온라인|오프라인|홈쇼핑|내수|수출|^기타$',n) for n in names):return False
    return True
def cells(z):return {k for x in z['children']+z['adjust'] for k in x['cells']}
def prep(z):
    if not quality(z):return dict(z,status='판매경로·지역 제외')
    return z
output={};records=[];companies=[];summary={}
for c,d in u.items():
    item=read(w/'output'/(c+'.json'))
    assert item.get('receipt')==d.get('q3')
    if item['rows']:assert item['statement'].get('TQA') and not any(row.get('prior') for row in item['rows'])
    prior=read(root/'code765_q9uj_cql/output'/(c+'.json')) if c in old else None
    if prior:assert prior.get('receipt')==item.get('receipt')
    parents=[prep(z) for z in before.get(c,[]) if eligible(z)]
    used=set(k for z in parents if ok(z) for k in cells(z))
    ls=[]
    for parent in parents:
        z=dict(parent)
        candidates=opts.get(c,{}).get(z['parent'],[])
        if candidates:
            assert z['status']=='세부 금액 미확보'
            for cand in sorted(candidates,key=lambda o:(o['link'],bool(o.get('control')),o['axis']=='사업부 묶음 전체',-abs(o['delta'])),reverse=True):
                if not quality(cand) or used&cells(cand):continue
                z=dict(cand)
                if not z['link']:
                    z['candidateRef']=z.pop('control','')
                if ok(z):used.update(cells(z))
                break
        z['added']=ok(z) and not ok(parent)
        z['oldStatus']=parent['status']
        z['scope']='기존 표본' if c in old else '신규 편입'
        ls.append(z)
        for x in (z.get('children',[])+z.get('adjust',[]) or [{}]):
            records.append([c,d['name'],z['scope'],z['parent'],z['amount'],parent['status'],z['status'],int(z['added']),z.get('axis'),x.get('name'),x.get('amount'),','.join(x.get('cells',[])),z.get('sum'),z.get('delta'),z.get('control'),z.get('subtotal'),z.get('difference'),d['q3']])
    output[c]=ls
    proven=[z for z in ls if ok(z)]
    companies.append([c,d['name'],'기존 표본' if prior else '신규 편입',d.get('q3',''),len(prior['rows']) if prior else '',len(item['rows']),len(parents),sum(map(ok,parents)),len(proven),sum(z['added'] for z in ls),sum(len(z['children']) for z in proven),' | '.join(z['parent'] for z in proven if z['added'])])
save(dest/'result.json',output)
save(dest/'verified.json',{c:[z for z in ls if ok(z)] for c,ls in output.items() if any(map(ok,ls))})
cols='종목코드 회사 표본 사업부 사업부금액원 기존판정 개선판정 추가검산통과 기준 하위항목 금액원 셀 구성합계원 사업부차이원 검산셀 비교액원 소계차이원 접수번호'
write('compare.csv',cols,records)
write('added.csv',cols,[r for r in records if r[7]])
write('verified.csv',cols,[r for r in records if '검산' in r[6]])
write('companies.csv','코드 기업 구분 3분기접수번호 이전추출행 현재추출행 대상사업부 개선전검산 개선후검산 추가사업부 하위항목수 추가사업부명',companies)
for title,cs in [('전체',set(u)),('기존 표본',set(u)&set(old)),('신규 편입',set(u)-set(old))]:
    group=[r for r in companies if r[0] in cs];ls=[z for c in cs for z in output[c]];passed=[z for z in ls if ok(z)]
    out=dict(n=len(cs),xml=sum(bool(r[3]) for r in group),sales=sum(bool(r[5]) for r in group),scope=sum(bool(r[6]) for r in group),parents=len(ls),old=sum(r[7] for r in group),new=len(passed),children=sum(r[10] for r in group),before=sum(bool(r[7]) for r in group),after=sum(bool(r[8]) for r in group),addedCompanies=sum(bool(r[9]) for r in group),initial=sum(ok(prep(z)) for c in cs for z in previous.get(c,[]) if eligible(z)),exact=sum(z['difference']==0 for z in passed),status=dict(Counter(z['status'] for z in ls)))
    print(title,out);summary[title]=out
save(dest/'summary.json',summary)

