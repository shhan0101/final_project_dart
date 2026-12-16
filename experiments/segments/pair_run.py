from pair_workers import *
def cell(s,ref):
    t,k=ref.split(':')
    assert s['ts'][t].unit=='백만원'
    return int(re.search(r'\b'+k+r'=([0-9,]+)', ' '.join(s['ts'][t].grid))[1].replace(',',''))*1000000
def catalog(s):
    if s['c']==pair[1]:
        return {k:dict(label=r[1],parent=r[0],won=sum(map(int,r[2:]))*10**8,scope='연결 IR') for k,r in pack(s)[1]['rows'].items()}
    d={}
    for t,company,rows,col in [('T28','대한통운',range(2,6),3),('T32','올리브영',range(3,5),2),('T11','ENM',[6],2),('T273','종속기업 요약',[7,9],8)]:
        for r in rows:
            k=f'{t}:R{r}C{col}'
            label=s['ts'][t].grid[r-1].split('=',1)[1].split(' R')[0]
            d[k]=dict(label=label,won=cell(s,k),scope=company)
    return d
def select(s):
    c=s['c'];a=s['attempts'];data=dict(target=s['todo'],parents=baseinfo(s),evidence=s['board'],catalog=catalog(s))
    if a:
        data.update(previous=s['matched'],check=s['checks'],extra={k:block(s['ts'][k])[:2]+[s['ts'][k].grid[:8]] for k in (['T36','T213'] if a==1 else ['T199','T273'])})
    z=agent(c,57+a,'검토 후 부문별 세부매출 근거 선택. workers의 id는 행번호일 수 있음. 반드시 catalog 원본 키를 ref로, parents.id를 parent로. '+taxonomy+' 광고·콘텐츠 15, C2C 13, 클라우드 4. 혼합 서비스 0. 하위표 기타 반드시 포함. 자회사 상세표는 전체 구성행 모두 포함해 참고용 시나리오로만 집계. 요약과 상세 중복 금지. 합계 근접을 이유로 선택 금지. 추가 표는 범위 점검용. {"rows":[{"parent":0,"ref":"","tags":[1]}],"why":""}',data)
    if c==pair[0] and any(r['ref'].startswith('T273') for r in z['rows']):
        z['excluded']=[r for r in z['rows'] if r['ref'].startswith('T273')]
        z['rows']=[r for r in z['rows'] if r not in z['excluded']]
    return dict(matched=z,attempts=a+1)
def verify(s):
    d=catalog(s);rows=s['matched']['rows'];checks=[]
    keys=[r['ref'] for r in rows];assert len(keys)==len(set(keys)) and set(keys)<=set(d)
    assert all(r['parent'] in s['todo'] for r in rows)
    for i in s['todo']:
        n=s['ns'][i];ks=[r['ref'] for r in rows if r['parent']==i]
        # A parent label in the original consolidated breakdown is required.
        linked={k for k,v in d.items() if v.get('parent')==n['name']}
        scope=bool(ks) and set(ks)<=linked and len({d[k]['scope'] for k in ks})==1
        expected=linked or {k for k,v in d.items() if v['scope']!='종속기업 요약' and not v.get('parent')}
        complete=bool(ks) and set(ks)==expected
        total=sum(d[k]['won'] for k in ks);diff=total-n['won']
        checks.append(dict(parent=n['name'],sum_won=total,difference=diff,error_pct=100*diff/n['won'],complete=complete,scope=scope,within5=abs(diff)*20<n['won'],passed=scope and complete and abs(diff)*20<n['won'],refs=ks))
    save(out/f"check{s['c']}-{s['attempts']}.json",checks)
    return dict(checks=checks)
from pair_deep import scan,targets
def route(s):
    failed=any(not x['passed'] for x in s['checks'])
    if failed and s['attempts']<3:return 'select'
    if failed or targets(s,catalog(s)):return 'deep_search'
    return END
def run(c):
    g=graph1()
    for f in [workers,select,verify]:g.add_node(f.__name__,f)
    g.add_edge('plan','workers');g.add_edge('workers','select');g.add_edge('select','verify')
    g.add_node('deep_search',lambda s:scan(s,catalog(s)))
    g.add_conditional_edges('verify',route)
    g.add_edge('deep_search',END)
    s=g.compile().invoke(dict(c=c))
    result={k:v for k,v in s.items() if k not in ['ts','ns']}
    result.update(catalog=catalog(s),parents=baseinfo(s))
    if c==pair[0]:
        result['parents'].append(dict(id=4,name='기타',won=cell(s,'T191:R4C6'),source='T191'))
        result['items'].append(dict(id=4,tags=[30]))
        assert sum(x['won'] for x in result['parents'])==cell(s,'T191:R4C8')
    save(out/f'result{c}.json',result)
    print(c,s['checks'])
if __name__=='__main__':
    with cf.ThreadPoolExecutor(2) as pool:list(pool.map(run,pair))

