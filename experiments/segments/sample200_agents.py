from sample200_replay import *
from collections import Counter
ledger=base/'calls.json'
class Guard:
    def __init__(self,client):
        self.responses=self
        self.remote=client.responses
        self.log=s.read(ledger) if ledger.exists() else []
        self.stop=any(i.get('status') in (429,401,403,'pending') for i in self.log)
    def create(self,**kw):
        if self.stop or len(self.log)>=100 or sum(x['code']==self.code for x in self.log)>=7:raise RuntimeError('request cap')
        rec=dict(code=self.code,stage=kw['text']['format']['name'],status='pending')
        self.log.append(rec);s.save(ledger,self.log)
        try:
            res=self.remote.create(**kw)
            rec.update(status=200,usage=res.usage.model_dump())
            return res
        except Exception as exc:
            rec.update(status=getattr(exc,'status_code',None),error=type(exc).__name__,reason=getattr(exc,'code',None))
            if rec['status'] in (401,403,429) or rec['status'] is None:self.stop=True
            raise
        finally:s.save(ledger,self.log)
def run():
    init()
    s.OUT=scan.ROOT=ex.ROOT=base;s.LOG=base/'memory'
    inputs={c:s.read(base/'first'/(c+'.json')) for c in sample}
    pending=[c for c,a in inputs.items() if not a['rows'] and a['statement'].get('TQA')]
    print('pending',len(pending),flush=True)
    if pending:
        api();guard=Guard(s.client);s.client=guard
        for c in pending:
            if guard.stop or len(guard.log)>=100:break
            if (base/'second'/(c+'.json')).exists():continue
            guard.code=c
            prev.second(c)
        print('calls',Counter(x['status'] for x in guard.log),flush=True)
    digest={}
    for c,a in inputs.items():
        fn=c+'.json';path=base/'second'/fn
        if not path.exists():path=base/'first'/fn
        z=s.read(path)
        if not z['rows'] and z['statement'].get('TQA'):
            f=scan.Filing(c,a['receipt'],extra_revenue=True)
            d=u[c];choice=dict(table_id='NONE',sha=f.sha,receipt=a['receipt'])
            candidate=scan.scan(f,d,choice,dict(selection_input=dict(pages={})),{c:d['half']} if d.get('half') else {})
            if candidate['rows']:
                path=base/'local'/fn;path.parent.mkdir(exist_ok=True)
                s.save(path,candidate)
        digest[c]=[path.parent.name,hashlib.sha256(path.read_bytes()).hexdigest()]
    s.save(base/'manifest.json',digest)
if __name__=='__main__':run()

