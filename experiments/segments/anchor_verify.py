"""Re-read selected Q3 XML cells and report one-level detail and candidates separately."""
from anchor import *

def verify(w):
    d=w/'anchor';result=read(d/'result.json');frozen=parents(w)
    assert result.keys()==frozen.keys()
    out=[];stats=Counter()
    for c,rs in result.items():
        a=read(w/'output'/(c+'.json'))
        q=a['receipt'];path=xml/c/(q+'.xml')
        assert q==read(w/'universe.json')[c]['q3'] and sha(path)==a['sha']
        assert len(rs)==len(frozen[c])
        need=set()
        for r in rs:
            z=r.get('split',{})
            need.update(k.split(':')[0] for k in r['refs']+(cells(z) if z else [])+[z.get('control','')] if k)
        tables={}
        for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',path.read_text(encoding='utf-8-sig'),re.S),1):
            if 'T'+str(i) in need:
                t=Table(i,m[0],'','','');_=t.grid;tables[t.id]=t
        units={}
        for p in [w/'segment_scan/grids'/(c+'.json'),w/'external/grids'/(c+'.json'),d/'grids'/(c+'.json')]:
            if p.exists():
                g=read(p);units.update({tid:b['unit'] for tid,b in g.get('grids',g).items()})
        def check(k,unit):
            tid,cell=k.split(':');t=tables[tid]
            ctx=t.meta[cell].get('ACONTEXT','')
            assert not ctx or ctx.startswith('CFY2026dTQA'),(c,k,ctx)
            return won(t,cell,unit)
        used=set()
        for r,orig in zip(rs,frozen[c]):
            assert all(r[k]==v for k,v in orig.items())
            amounts=[check(k,r['unit']) for k in r['refs']]
            value=amounts[0]-abs(amounts[1]) if r['basis']=='derived' else sum(amounts)
            assert value==r['amount'],(c,r['parent'],value,r['amount'])
            z=r.get('split',{})
            if z:
                ids=cells(z);ctrl=z.get('control')
                assert len(ids)==len(set(ids)) and ctrl not in ids
                assert not used.intersection(ids),(c,r['parent'])
                used.update(ids)
                assert z['amount']==value
                unit=next(k for k,v in SCALES.items() if v==z['unit'])
                for x in z['children']+z.get('adjust',[]):
                    assert sum(check(k,unit)for k in x['cells'])==x['amount'],(c,x)
                assert sum(check(k,unit)for k in ids)==z['sum']
                assert near(z['sum'],value,(len(ids)*z['unit']+len(amounts)*SCALES[r['unit']]+1)//2),(c,r['parent'],z['sum']-value)
                if ctrl:
                    sub=check(ctrl,units[ctrl.split(':')[0]])
                    assert sub==z['subtotal'] and near(z['sum'],sub,(len(ids)*z['unit']+SCALES[units[ctrl.split(':')[0]]]+1)//2),(c,r['parent'],sub)
                    if r['state'] in ('추가 검산','명칭 검토'):assert not set(ids).intersection(r['refs'])
            stats[r['state']]+=1
            for x in z.get('children',[{}]):
                out.append([c,a['company'],q,r['basis'],r['parent'],value,' '.join(r['refs']),r['state'],z.get('section'),z.get('control'),z.get('subtotal'),z.get('sum'),z.get('sum',value)-value if z else '',x.get('name'),x.get('amount'),' '.join(x.get('cells',[]))])
    with (d/'detail.csv').open('w',encoding='utf-8-sig',newline='')as f:
        wr=csv.writer(f);wr.writerow('코드 기업 접수번호 기준 사업부 사업부매출원 근거셀 상태 구간 대조셀 대조금액원 하위합원 차이원 하위항목 하위매출원 하위셀'.split());wr.writerows(out)
    print(stats)
if __name__=='__main__':verify(root/sys.argv[1])
