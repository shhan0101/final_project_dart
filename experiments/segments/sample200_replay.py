"""Fresh non-overlapping sample. No benchmark inputs."""
import sample30_replay as prev
from sample30_replay import u,random,s,scan,ex,api,ROOT,hashlib,recover
import sys,time
base=ROOT/'sample200_20261215'
sample=random.Random(20261215).sample(sorted(c for c,d in u.items() if d.get('q3') and c not in prev.sample),200)
assert len(set(sample))==200 and not set(sample).intersection(prev.sample)
prev.base=base
def local(c):
    fn=c+'.json';p=base/'first'/fn
    if p.exists():return
    prev.first(c)
    a=s.read(p)
    if a['rows'] or not a['statement'].get('TQA'):return
    f=scan.Filing(c,a['receipt'],extra_revenue=True)
    for hit in recover(a)['hits']:
        t=f.tables[hit['table']]
        if '영업부문' not in hit['title'] or '부문간제거' not in scan.flat(t.text):continue
        kind=scan.classify(t)
        if kind not in ('후보','교차표'):continue
        try:v=scan.verify(t,scan.parse(t,kind)[1])
        except (KeyError,ValueError,IndexError,StopIteration,ArithmeticError,AttributeError):continue
        if v['state']=='표내 일치' and not v['flags'] and scan.near(v['cells'],v['unit'],a['statement']['TQA']) and not scan.near(v['cells'],v['unit'],a['statement'].get('TQQ')):
            a.update(scope='사업부',rows=v['cells'],amount=v['amount'],unit=v['unit'],table=t.id,method='영업부문 주석 연결조정 검산')
            s.save(p,a);break
def init():
    for sub in ['first','second','memory','choices','agent3','python']:(base/sub).mkdir(parents=True,exist_ok=True)
    s.save(base/'sample.json',{c:u[c] for c in sample})
if __name__=='__main__':
    init()
    start=time.monotonic()
    for c in sample:local(c)
    print('seconds',time.monotonic()-start)

