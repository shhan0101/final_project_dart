"""Reproduce the Python path, then compare to the frozen 200-company output."""
import os,sys,json,hashlib,tempfile
from pathlib import Path
from collections import Counter
root=Path('results/etf_q3_gate').resolve()
out=root/'sample200_20261215'
work=Path(tempfile.mkdtemp(prefix='isolated_',dir=out))
xml=Path('../../dart_xml_20261212/main').resolve()
seen=set();denied=[];active=True
def audit(event,args):
    if not active:return
    if event=='socket.connect':raise PermissionError('offline')
    if event!='open' or not isinstance(args[0],str):return
    p=Path(os.path.abspath(args[0]))
    if p.is_relative_to(work):return
    if p.is_relative_to(xml) and p.suffix=='.xml':seen.add(p);return
    if p==root/'universe.json':return
    if p.is_relative_to(root.parent) or p.suffix.lower() in {'.xlsx','.xls','.csv','.sqlite','.db','.jsonl'}:
        denied.append(str(p));raise PermissionError(p)
sys.addaudithook(audit)
import sample200_replay as run
assert all(set(d)<=set('code name q3 half annual q1 other'.split()) for d in run.u.values())
run.base=run.prev.base=run.scan.ROOT=work
run.init()
for c in run.sample:
    run.local(c)
    p=work/'first'/(c+'.json');a=run.s.read(p)
    if not a['rows'] and a['statement'].get('TQA'):
        d=run.u[c];f=run.scan.Filing(c,a['receipt'],extra_revenue=True)
        b=run.scan.scan(f,d,dict(table_id='NONE',sha=f.sha,receipt=a['receipt']),dict(selection_input=dict(pages={})),{c:d['half']} if d.get('half') else {})
        if b['rows']:a=b
    run.s.save(work/(c+'.json'),a)
frozen={c:hashlib.sha256((work/(c+'.json')).read_bytes()).hexdigest() for c in run.sample}
run.s.save(work/'frozen.json',frozen)
active=False
assert not denied
man=run.s.read(out/'manifest.json')
assert set(man)==set(frozen)
def signature(a):
    return [a.get(k) for k in ('table','rows','amount','statement')]
diff=[]
for c,(folder,digest) in man.items():
    p=out/folder/(c+'.json')
    assert hashlib.sha256(p.read_bytes()).hexdigest()==digest
    if signature(run.s.read(p))!=signature(run.s.read(work/(c+'.json'))):diff.append(c)
from etf_key import source
counts=Counter()
for c in run.sample:
    t=source(c).get('target');a=run.s.read(work/(c+'.json'))
    counts['제외' if t is None else '미확정' if not a['rows'] else '일치' if abs(a['amount']-t)*1000<=abs(t) else '차이']+=1
result=dict(sample=len(man),xml_files=len(seen),denied=denied,changed=diff,identical_files=sum(frozen[c]==man[c][1] for c in man),evaluation=counts,folder=work.name)
print(result)
(out/'isolation_check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')

