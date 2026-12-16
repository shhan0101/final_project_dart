from verify_selected import verify
from route_replay import OUT,read,save,hashlib,Filing
from collections import Counter
DEST=OUT/'verified'
if __name__=='__main__':
    DEST.mkdir(exist_ok=True)
    counts=Counter();manifest={}
    for c,digest in read(OUT/'manifest.json').items():
        path=OUT/(c+'.json')
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
        a=read(path)
        f=Filing(c,a['receipt'])
        result=verify(f.tables[a['table']],a['cells']) if a['table'] else dict(state='추출 없음',cells=[],flags=[],changes=[])
        counts[result['state']]+=1
        if result['state']!='표내 일치' or result['changes']:print(a['company'],result['state'],result.get('reason'),result['changes'],result.get('diff'))
        dest=DEST/path.name
        save(dest,dict(**result,code=c,company=a['company'],receipt=a['receipt'],table=a['table'],sha=f.sha))
        manifest[c]=hashlib.sha256(dest.read_bytes()).hexdigest()
    assert len(manifest)==100
    save(DEST/'manifest.json',manifest)
    print(counts)
