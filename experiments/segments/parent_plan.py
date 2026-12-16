from scan_subs import *
from collections import Counter
from graphlib import TopologicalSorter
root=Path('results/etf_q3_gate')
def read(f):return json.loads(f.read_text(encoding='utf8'))
raw=read(out/'paired.json')
assert set(raw)==set(idx)
direct=set();rev=set();ev=defaultdict(set)
for c,records in raw.items():
    for i,v,x,p in records:
        edge=(c,p) if '종속' in v else (p,c)
        (rev if '종속' in v else direct).add(edge)
        ev[edge].add(('연결' if i==3 else '별도')+' '+v+' '+x)
def name(c):return idx[c]['회사']
def write(n,head,data):
    with (out/(n+'.csv')).open('w',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file);w.writerow(head.split());w.writerows(data)
print(len(direct),len(rev),len(direct&rev))
print('multi',[(name(c),[name(p) for p,d in direct|rev if d==c]) for c,n in Counter(c for p,c in direct|rev).items() if n>1][:12])
etf=set(read(root/'universe.json'))&idx.keys()
kospi={c for c in idx if idx[c]['시장']=='KOSPI'}
def cache(c):
    for folder in ('kospi_q3_52s2igp9/output','q3_segment_review/output','code765_q9uj_cql/output','final'):
        path=root/folder/(c+'.json')
        if not path.exists():continue
        a=read(path)
        if a.get('receipt')!=idx[c]['접수번호'] or a.get('sha')!=idx[c]['SHA256']:continue
        goal=a.get('statement',{}).get('TQA')
        if goal and goal>0 and a.get('rows') and all(type(x.get('krw'))==int for x in a['rows']):
            if abs(sum(x['krw'] for x in a['rows'])-goal)*100<goal:return folder
    return ''
cached={c:cache(c) for c in set(d for p,d in direct|rev)|etf|kospi}
summary=[]
known=Counter(c for p,c in direct)
conflicts={c for c in known if known[c]>1}
core={(p,c) for p,c in direct if c not in conflicts}
expanded=core|{(p,c) for p,c in rev if not known[c] and sum(child==c for _,child in rev)==1}
write('review','상위코드 상위기업 하위코드 하위기업 근거',[[p,name(p),c,name(c),' / '.join(sorted(ev[p,c]))] for p,c in sorted((direct|rev)-expanded)])
def calc(label,base,edges):
    deps=defaultdict(set)
    for p,c in edges:deps[p].add(c)
    seen=set(base);todo=set(base);hops=[]
    while todo:
        todo={d for c in todo for d in deps[c]}-seen
        if todo:hops.append(len(todo))
        seen.update(todo)
    plan=TopologicalSorter({c:deps[c] for c in seen})
    plan.prepare();order=[]
    while plan.is_active():
        now=sorted(plan.get_ready());order.append(now);plan.done(*now)
    children={d for p in seen for d in deps[p]}
    new=seen-base
    line=[label,len(base),sum(bool(deps[c]) for c in base),len(children),len(new),len(seen),sum(bool(cached[c]) for c in new),sum(not cached[c] for c in seen),sum(not cached[c] for c in children),len(order),str(hops)]
    print(line);summary.append(line)
    write(label,'순서 코드 회사 시장 구분 직접하위후보 기존1퍼센트미만원자료 접수번호',[[i,c,name(c),idx[c]['시장'],'추가' if c in new else '기본',','.join(name(k) for k in sorted(deps[c])),cached[c],idx[c]['접수번호']] for i,batch in enumerate(order,1) for c in batch])
    print('batches',list(map(len,order)),'cache',sum(bool(cached[c]) for c in children),'unresolved',sum(bool(p in seen and d not in seen) for p,d in (direct|rev)-expanded))
    if label.startswith('ETF'):print('CJ',[(name(p),name(c)) for p,c in sorted(edges) if p in seen and p in ('001040','097950','035760')])
for n,b in [('ETF',etf),('KOSPI',kospi)]:
    for k,e in [('both',core&rev),('direct',core),('expanded',expanded)]:calc(n+'_'+k,b,e)
write('summary','시나리오 기본기업 하위보유기업 하위고유기업 추가기업 총기업 추가중캐시 전체재검사 하위재검사 단계수 단계별추가',summary)
write('edges','상위코드 상위회사 하위코드 하위회사 출처 근거',[[p,name(p),c,name(c),'양쪽' if (p,c) in direct&rev else '자회사' if (p,c) in direct else '모회사',' / '.join(sorted(ev[p,c]))] for p,c in sorted(direct|rev)])
plan=list(csv.DictReader((out/'ETF_expanded.csv').open(encoding='utf-8-sig')))
scope={r['코드'] for r in plan}
children={c:p for p,c in expanded if p in scope}
pending={c for p,c in (direct|rev)-expanded if p in scope and c not in scope}
todo=[]
for c in sorted(pending):
    todo.append(['보류',c,name(c),' / '.join(name(p) for p,d in direct|rev if d==c),'관계 점검','미판정',idx[c]['접수번호']])
for row in plan:
    c=row['코드']
    if c in children:
        todo.append([row['순서'],c,name(c),name(children[c]),row['구분'],'기간 확인' if idx[c]['종류']!='분기' else '재사용 후보' if cached[c] else '추출·재검산',idx[c]['접수번호']])
write('ETF_children','순서 종목코드 회사 상위후보 범위 1차매출 접수번호',todo)
print(Counter(x[5] for x in todo))
print([(name(c),idx[c]['종류'])for c in scope if idx[c]['종류']!='분기'])
