"""Offline replay of frozen model choices. Export raw and guarded results separately."""
from revenue_agent50 import RUN,load,submit,digest,csv,Counter,median,save
from summarize import estimate
import re,sqlite3,math
from contextlib import closing

def guard(d,a):
    if d['single']:return 'single',0,'별도 단일부문 명시'
    if not a:return 'review',0,'도구 검증 실패'
    k,i=a['kind'],a['id']
    if not i:
        products=[j for j,p in enumerate(d['plans'],1) if not p['eligible'] and '품목별 구분' in p['context'] and p['delta']==0]
        if len(products)==1:return 'product',products[0],'별도 품목별 표 전액 검산, 공식 사업부 제외'
        return k,i,''
    p=d['plans'][i-1]
    h=p['context']+' '+' '.join(p['headers'])
    labels=[re.sub(r'\s','',z['name']) for z in p['roots']]
    if p['eligible'] and '부문 소계 교차검산' in h:
        return 'segment',i,'제품별 블록의 부문 소계 교차검산'
    if all(re.match(r'^(제품매출|상품매출|용역매출|재화매출|라이선스매출|기타원천|재화의판매|용역의제공|고객과의계약|배당|임대|로열티수익|기타수익)',v) for v in labels):
        return 'account',i,'수익유형만 존재'
    if k=='segment' and '부문' not in h and '사업부' not in h:
        return 'review',0,'사업부 근거 부족'
    return k,i,''

def report():
    ds=load(RUN/'data.json')
    with (RUN.parent/'parent_only'/'coverage.csv').open(encoding='utf-8-sig') as f:
        old={r['code']:r for r in csv.DictReader(f)}
    assert len(ds)==len(old)==len({d['code'] for d in ds})==50
    rows=[];cells=[];usage=[];times=[];changes=[];second=[];elapsed=[]
    for d in ds:
        code=d['code'];r=load(RUN/(code+'.response.json'))
        assert r['digest']==digest(d) and old[code]['receipt']==d['receipt'] and int(old[code]['total_krw'])==d['total']
        usage.append(r['usage']);times.append(r['seconds'])
        a=r.get('answer');raw=a['kind'] if a else 'invalid'
        if a:submit(d,a)
        history=[r]
        if (RUN/(code+'.step3.json')).exists():
            expanded=load(RUN/(code+'.evidence.json'))['data']
            assert all(expanded[key]==d[key] for key in d if key!='plans')
            assert expanded['plans'][:len(d['plans'])]==d['plans']
            d=expanded
            for step in (2,3):
                item=load(RUN/(code+f'.step{step}.json'))
                usage.append(item['usage']);times.append(item['seconds']);history.append(item)
            a=history[-1].get('args')
            if a:submit(d,a)
        second.append(a['kind'] if a else 'invalid')
        elapsed.append(sum(item['seconds'] for item in history))
        k,i,note=guard(d,a)
        p=d['plans'][i-1] if i else None
        for row in submit(d,dict(kind=k,id=i)):
            cells.append((code,d['name'],d['receipt'],k,*row))
        baseline=old[code]['status']
        if (baseline=='부문별 검산')!=(k=='segment'):changes.append(d['name'])
        rows.append((code,d['name'],d['receipt'],baseline,raw,k,d['total'],str(d['source']),p['table'] if p else None,p['delta'] if p else None,
                     note,(a or {}).get('reason',''),d['single'],len(d['plans']),k not in ['segment','single'],round(elapsed[-1],3),float(sum(estimate(item['usage']) for item in history)),len(history),second[-1]))
    with closing(sqlite3.connect(RUN/'results.sqlite')) as db,db:
        for name,cols,data in [('coverage','code,company,receipt,baseline,first_choice,final_kind,total_krw,total_cell,table_id,delta_krw,guard_reason,model_reason,single_evidence,candidates,needs_review,seconds,estimated_usd,calls,last_choice',rows),
                               ('revenue_rows','code,company,receipt,kind,role,label,krw,cells,label_cell',cells),
                               ('segment_export','code,company,receipt,kind,role,label,krw,cells,label_cell',[r for r in cells if r[3:5]==('segment','row')])]:
            db.execute(f'DROP TABLE IF EXISTS {name}')
            db.execute(f'CREATE TABLE {name}({cols})')
            db.executemany(f"INSERT INTO {name} VALUES({','.join('?' for _ in cols.split(','))})",data)
            with (RUN/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(cols.split(','));w.writerows(data)
        db.execute("CREATE VIEW IF NOT EXISTS segments AS SELECT * FROM revenue_rows WHERE kind='segment' AND role='row'")
        assert not db.execute("""SELECT code FROM revenue_rows JOIN coverage USING(code)
            GROUP BY code HAVING SUM(krw)-total_krw<>delta_krw""").fetchall()
    stats=dict(local_seconds=load(RUN/'local.json')['seconds'],raw=Counter(r[4] for r in rows),final=Counter(r[5] for r in rows),
               prior=Counter(r[3] for r in rows),changed_segments=changes,segment_rows=sum(r[3:5]==('segment','row') for r in cells),
               median_seconds=median(times),p95_seconds=sorted(times)[math.ceil(.95*len(times))-1],input_tokens=sum(u['input_tokens'] for u in usage),
               output_tokens=sum(u['output_tokens'] for u in usage),usd=float(sum(map(estimate,usage))),
               max_segment_error_pct=max(abs(r[9])/r[6]*100 for r in rows if r[5]=='segment'))
    stats.update(calls=len(times),after_search=Counter(second),company_median=median(elapsed),company_p95=sorted(elapsed)[47])
    save(RUN/'summary.json',stats);print(stats)
if __name__=='__main__':report()
