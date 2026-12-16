"""Fresh Q3 sample, isolated from legacy choices, benchmark loaded by separate report."""
import random,sys,hashlib
from etf_universe import ROOT,s,api,ThreadPoolExecutor
from revenue_rescue import recover
import etf_period_scan as scan
import exception3 as ex
from period_gate import statement
base=ROOT/'sample30_20261215'
u=s.read(ROOT/'universe.json')
sample=random.Random(20261215).sample(sorted(c for c,d in u.items() if d.get('q3')),30)
def first(c):
    d=u[c];n=d['q3'];fn=c+'.json';f=scan.Filing(c,n)
    a=dict(code=c,company=d['name'],receipt=n,statement=statement(c,n),sha=f.sha)
    r=recover(a)
    if r['options']:a.update(r['options'][0])
    else:a.update(rows=[])
    s.save(base/'first'/fn,dict(a,hit_count=len(r['hits'])))
    print(d['name'],a.get('table','-'),a.get('scope','-'),flush=True)
def second(c):
    d=u[c];n=d['q3'];fn=c+'.json';p=base/'python'/fn
    if not p.exists():
        s.select((c,d['name'],n))
        choice=s.read(s.OUT/'choices'/fn)
        if choice.get('error') or choice.get('pending'):
            a=s.read(base/'first'/fn)
            f=scan.Filing(c,n,extra_revenue=True)
            for hit in recover(a)['hits']:
                t=f.tables[hit['table']]
                if '영업부문' not in hit['title'] or '부문간제거' not in scan.flat(t.text):continue
                kind=scan.classify(t)
                if kind not in ('후보','교차표'):continue
                v=scan.verify(t,scan.parse(t,kind)[1])
                if v['state']=='표내 일치' and not v['flags'] and scan.near(v['cells'],v['unit'],a['statement']['TQA']) and not scan.near(v['cells'],v['unit'],a['statement'].get('TQQ')):
                    a.update(scope='사업부',rows=v['cells'],amount=v['amount'],unit=v['unit'],table=t.id,method='영업부문 주석 연결조정 검산')
                    break
            a['api_error']=choice.get('error','pending')
            s.save(base/'second'/fn,a)
            return
        f=scan.Filing(c,n)
        a=scan.scan(f,d,choice,s.read(s.OUT/'memory'/fn),{c:d['half']} if d.get('half') else {})
        s.save(p,a)
    ex.one(p)
    a=s.read(p);log=base/'agent3'/fn
    if log.exists():
        l=s.read(log);key=l['plan']
        if key=='HOLD':a=ex.forward(a,l) or a
        elif key!='KEEP':a.update(l['payload']['plans'][key])
        a.update(review=l['reason'],plan=key)
    s.save(base/'second'/fn,a)
    print(d['name'],a.get('table','-'),a.get('plan','-'),flush=True)
if __name__=='__main__':
    for sub in ['first','second','memory','choices','agent3','python']:(base/sub).mkdir(parents=True,exist_ok=True)
    s.save(base/'sample.json',{c:u[c] for c in sample})
    if '--agents' not in sys.argv:
        for c in sample:first(c)
    else:
        pending=[c for c in sample if not s.read(base/'first'/(c+'.json'))['rows']]
        print('pending',len(pending),flush=True)
        if pending:
            s.OUT=scan.ROOT=ex.ROOT=base
            if '--retry' in sys.argv:
                s.OUT=base/'retry'
                for sub in ['memory','choices']:(s.OUT/sub).mkdir(exist_ok=True,parents=True)
            s.LOG=base/'memory'
            s.LOG=s.OUT/'memory'
            api()
            with ThreadPoolExecutor(5) as pool:list(pool.map(second,pending))
        digest={}
        for c in sample:
            fn=c+'.json';firstp=base/'first'/fn
            p=firstp if s.read(firstp)['rows'] else base/'second'/fn
            digest[c]=[p.parent.name,hashlib.sha256(p.read_bytes()).hexdigest()]
        s.save(base/'manifest.json',digest)

