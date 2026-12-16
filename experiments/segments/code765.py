"""Offline DART only. No benchmark or inference API is used by the workers."""
import os,sys,json,hashlib,time,subprocess,tempfile
from pathlib import Path
root=Path('results/etf_q3_gate').resolve()
xml=Path('../../dart_xml_20261212/main').resolve()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf8'))
def worker(work,i,count):
    seen=set();denied=[]
    def audit(event,args):
        if event=='socket.connect':
            denied.append('network');raise PermissionError('offline')
        if event!='open' or not isinstance(args[0],str):return
        p=Path(os.path.abspath(args[0]))
        if p.is_relative_to(work) or p==root/'universe.json':return
        if p.is_relative_to(xml) and p.suffix=='.xml':seen.add(p.stem);return
        if p.is_relative_to(root.parent) or p.suffix.lower() in {'.xlsx','.xls','.csv','.sqlite','.db','.jsonl'}:
            denied.append(str(p));raise PermissionError(p)
    sys.addaudithook(audit)
    import sample200_replay as run
    run.base=run.prev.base=run.scan.ROOT=work
    for c in sorted(run.u)[i::count]:
        d=run.u[c]
        if not d.get('q3'):
            a=dict(company=d['name'],code=c,rows=[],reason='9월 분기 XML 없음')
        else:
            run.local(c)
            a=read(work/'first'/(c+'.json'))
            if not a['rows'] and a['statement'].get('TQA'):
                f=run.scan.Filing(c,a['receipt'],extra_revenue=True)
                b=run.scan.scan(f,d,dict(table_id='NONE',sha=f.sha,receipt=a['receipt']),dict(selection_input=dict(pages={})),{c:d['half']} if d.get('half') else {})
                if b['rows']:a=b
        run.s.save(work/'output'/(c+'.json'),a)
    save(work/f'worker{i}.json',dict(receipts=sorted(seen),denied=denied))
    assert not denied
def main():
    started=time.monotonic()
    u=read(root/'universe.json')
    assert len(u)==765 and all(set(d)<=set('code name q3 half annual q1 other'.split()) for d in u.values())
    work=Path(tempfile.mkdtemp(prefix='code765_',dir=root))
    for k in ['first','output']:(work/k).mkdir()
    print(work,flush=True)
    count=4
    jobs=[subprocess.Popen([sys.executable,'-X','utf8',__file__,str(work),str(i),str(count)],stdout=subprocess.DEVNULL) for i in range(count)]
    statuses=[j.wait() for j in jobs]
    assert not any(statuses),statuses
    logs=[read(work/f'worker{i}.json') for i in range(count)]
    seen=set().union(*(set(x['receipts']) for x in logs))
    assert all(not x['denied'] for x in logs) and all(d['q3'] in seen for d in u.values() if 'q3' in d)
    frozen={c:sha(work/'output'/(c+'.json')) for c in u}
    save(work/'manifest.json',frozen)
    audit=dict(universe=len(u),q3=sum('q3' in d for d in u.values()),xml_read=len(seen),blocked_attempts=0,api_calls=0,seconds=round(time.monotonic()-started,2),manifest_sha256=sha(work/'manifest.json'))
    save(work/'isolation.json',audit)
    print(audit,flush=True)
    from sales_paths import publish
    publish(work,refresh=True)
if __name__=='__main__':
    if len(sys.argv)==4:worker(Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]))
    else:main()
