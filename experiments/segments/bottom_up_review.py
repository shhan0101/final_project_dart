"""Read-only reconciliation of the same leaf ledger at two levels."""
from pathlib import Path
from theme_ledger import read_frozen
from collections import Counter
import csv,json,sys

def audit(ds):
    company=[];segment=[]
    for d in ds:
        a=d['audit']
        adj=sum(r['won'] for r in a['adjustments'])
        children=[]
        for n,rr in d['themes'].items():
            ids={r['parent'] for r in rr}
            target=sum(a['parents'][i]['expected'] for i in ids) if d['l'] else None
            children.append(dict(name=n,base=target,rows=rr,kind='사업부 표 없음' if not d['l'] else
                '독립 분리' if any(r['split'] for r in rr) else '동일명 합산' if len(ids)>1 else '상위액 유지'))
        def summarize(parts,base,name,kind,delta=0):
            items=[r for g in parts for r in g['rows']]
            amount=sum(r['v'] for r in items)
            split=[r for r in items if r['split']]
            return dict(company=d['name'],code=d['c'],name=name,base=base,kind=kind,
                raw=amount,adj=delta,net=amount+delta,count=len(items),split=len(split),
                only=sum(r['v'] for r in split) if split else None,parts=parts)
        company.append(summarize(children,a['company']['expected'],d['name'],d['scope'],adj))
        company[-1]['adjustments']=a['adjustments']
        assert company[-1]['net']==a['net']
        if d['l']:
            assert sum(len(g['rows']) for g in children)==sum(map(len,d['themes'].values()))
            for g in children:segment.append(summarize([g],g['base'],g['name'],g['kind']))
    return company,segment

def main(folder):
    out=folder/'evaluation'
    ds=read_frozen(folder)['companies']
    co,sg=audit(ds)
    data=[co,sg]
    for filename,rows,limit in [('by_company',co,1),('by_segment',sg,5)]:
        with (out/(filename+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow('기업 코드 대상 범위 기준액원 전체행수 단순합원 조정원 조정후합원 단순차액원 단순오차율% 조정후차액원 조정후오차율% 단순판정 조정후판정 독립세부행수 독립세부합원 독립세부커버율%'.split())
            for x in rows:
                b=x['base']
                def verdict(v):return ('통과' if abs(v-b)*100<limit*b else '검토') if b else '비교 불가'
                w.writerow([x[k] for k in 'company code name kind base count raw adj net'.split()]+
                    [v for k in ('raw','net') for v in ((x[k]-b,100*abs(x[k]-b)/b) if b else (None,None))]+
                    [verdict(x['raw']),verdict(x['net']),x['split'],x['only'],100*x['only']/b if b and x['only'] else None])
    html=Path('bottom_up_review.html').read_text(encoding='utf8').replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('<',r'\u003c'))
    (out/'bottom_up.html').write_text(html,encoding='utf8')

if __name__=='__main__':main(Path(sys.argv[1]))
