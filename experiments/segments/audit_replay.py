"""Bounded offline replay of unverified extractions, with no benchmark access."""
from etf_period_scan import *
from exception3 import forward,proposals
from etf_universe import source
from collections import Counter
u=read(ROOT/'universe.json')
prior={c:d['half'] for c,d in u.items() if 'half' in d}
def find_totals(f,a):
    y=a['statement'].get('TQA')
    if not y:return []
    hits=[]
    for t in f.tables.values():
        if t.unit not in SCALES or not relevant(t):continue
        for k,v in re.findall(r'(R\d+C\d+)=([\d,]+(?:\.\d+)?)(?=\s|$)',' '.join(t.grid)):
            if not re.fullmatch(r'[\d,]+(?:\.\d+)?',v.strip()):continue
            amount=number(v)
            if amount is None:continue
            if abs(amount*SCALES[t.unit]-y)*2<=SCALES[t.unit]:
                hits.append([t.id,k,v,t.unit,t.text[:70]])
                break
    return hits
def run():
    out={};audit={}
    for c,d in u.items():
        if 'q3' not in d:continue
        fn=c+'.json'
        orig=read(ROOT/'python'/fn);a=read(ROOT/'final'/fn)
        if a.get('plan')=='HOLD':
            a=forward(orig,read(ROOT/'agent3'/fn)) or a
        if not a['rows']:
            f=Filing(c,d['q3'])
            p,m=source(c)
            fresh=scan(f,d,read(p),read(m),prior)
            audit[c]=dict(statement=fresh['statement'],hits=find_totals(f,fresh),trace=fresh['trace'])
            if fresh['rows']:
                a=dict(fresh,state='재추출 잠정',approved=False,allow_theme=False)
            elif fresh['statement'].get('TQA'):
                plans=proposals(fresh,f)
                if plans:
                    key=next(iter(plans))
                    a=dict(fresh,**plans[key],candidate=key,state='재탐색 잠정',approved=False,allow_theme=False)
            if a['rows']:a.pop('reason',None)
        if a['rows']:assert sum(r['krw'] for r in a['rows'])==a['amount']
        out[c]=a
    s.save(ROOT/'audit.json',audit)
    s.save(ROOT/'downstream.json',out)
    print(Counter(a['state'] for a in out.values()))
if __name__=='__main__':
    run()
    from revenue_rescue import pipeline
    pipeline()
