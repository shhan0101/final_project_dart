"""Run selected production extractors on in-memory variants. No writes to filings or DB."""
import re
from copy import deepcopy
from parent_only import extras
from parent_more import body,repeated,balanced
from verified_tables import ROOT,DEST,load,c,ordinary,read,sha

def probe():
    reports={r['receipt']:r for r in read(ROOT/'results/2026Q3/reports.csv')}
    coverage={r['receipt']:r for r in read(DEST.parent/'parent_only/coverage.csv')}
    def table(n,j):
        b=(ROOT.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_bytes()
        assert sha(b)==reports[n]['sha256']
        s=b.decode('utf-8-sig')
        a=[m.start() for m in re.finditer('<TABLE ',s)][j-1]
        end=s.index('</TABLE>',a)+8
        before=s[a-1800:a]
        t=c.table(j,s[a:end],before[-1200:])
        return t,int(coverage[n]['total_krw']),c.compact(c.clean(before)),c.compact(c.clean(s[end:end+350]))
    def compare(label,fn,t,target):
        orig=fn(t)
        assert orig and balanced(t,orig,target)
        changed=deepcopy(t)
        changed.cells['EMPTY']=''
        for row in changed.grid:row.insert(0,'EMPTY')
        print(label,len(orig),'blank leading column',len(fn(changed)))
    t,target,pre,post=table('20261116001074',13)
    def sk(tab,foot):
        return next((roots for _,_,roots in body(tab,pre,foot,target,'SK')),[])
    assert '별도재무제표기준' in post
    compare('SK T13',lambda tab:sk(tab,post),t,target)
    print('SK T13 footnote',len(sk(t,post)),len(sk(t,post.replace('별도재무제표기준','별도기준'))))
    t,target,_,_=table('20261116002067',924)
    compare('Kangwon T924',lambda tab:repeated(tab,target),t,target)
    alt=deepcopy(t)
    for row in alt.grid:row[4],row[5]=row[5],row[4]
    print('Kangwon T924 swap 3-month and YTD columns',len(repeated(t,target)),len(repeated(alt,target)))
    t,target,_,_=table('20261112000693',639)
    def ext(tab):
        return next((roots for roots,_,_ in ordinary(tab,target)),[])
    compare('Lotte T639',ext,t,target)
    alt=deepcopy(t)
    for k,v in t.cells.items():alt.cells[k]=v.replace('외부고객으로부터의 수익','외부고객 수익')
    print('Lotte T639 label',len(ext(t)),len(ext(alt)))
if __name__=='__main__':probe()
