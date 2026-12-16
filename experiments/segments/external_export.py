"""Replay selected amounts from the original filing before exporting."""
from child_validate import *
import csv

def export(w):
    out=w/'external'
    e=read(out/'strict.json')
    source=read(out/'confirmed.json')
    more=read(out/'more.json')
    assert e.keys()==source.keys()
    companies=[];segments=[];children=[];extra=[]
    counters=Counter()
    for c,v in read(w/'universe.json').items():
        a=read(w/'output'/(c+'.json'))
        target=a.get('statement',{}).get('TQA')
        b=e.get(c);q=v.get('q3')
        base=[c,v['name'],q,'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+q if q else '']
        state='외부매출 확인' if b else '3분기 공시 미확보' if not q else '누적 기준 미확보' if not target else '복수 사업부 외부매출 미확정'
        companies.append(base+[state,target,b and b['total'],b and b['delta'],b and len(b['parts'])])
        if not b and c not in more:continue
        path=xml/c/(q+'.xml')
        assert q==a['receipt'] and sha(path)==a['sha']
        tables={}
        splits=[p['split'] for p in b['parts'] if 'split' in p] if b else []
        need={z['table'] for z in splits+more.get(c,[])}
        if b:need.add(b['table'])
        for z in splits+more.get(c,[]):
            need.update(k.split(':')[0] for k in z['refs']+[z['control']] if k) if z.get('control') else None
        for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',path.read_text(encoding='utf-8-sig'),re.S),1):
            if 'T'+str(i) in need:
                t=Table(i,m[0],'','','');_=t.grid;tables[t.id]=t
        grids=read(out/'grids'/(c+'.json'))
        gp=w/'segment_scan/grids'/(c+'.json')
        if gp.exists():grids={**read(gp)['grids'],**grids}
        def value(ref):
            tid,k=ref.split(':');t=tables[tid]
            ctx=t.meta[k].get('ACONTEXT','')
            assert not ctx or ctx.startswith('CFY2026dTQA'),(c,ref,ctx)
            return won(t,k,grids[tid]['unit'])
        if b:
            assert sum(p['amount'] for p in b['parts'])==b['total']==target+b['delta']
            assert abs(b['delta'])*1000<=target
            assert len(b['parts'])==len(source[c]['parts'])
            for p,r in zip(b['parts'],source[c]['parts']):
                assert all(p[k]==v for k,v in r.items())
                cells=[]
                for k in ['direct','gross','internal']:
                    item=p[k]
                    if item:
                        ref=b['table']+':'+item[0]
                        assert value(ref)==item[1],(c,ref,item,value(ref))
                        cells.extend([item[1],ref])
                    else:cells.extend(['',''])
                from external_q3 import table_sign
                sign=table_sign(b['parts'],SCALES[b['unit']])
                assert p['amount']==(cells[0] if p['direct'] else cells[2]+sign*cells[4])
                z=p.get('split',{})
                if z:assert z['amount']==(cells[2] if z['basis']=='총액만' else p['amount'])
                segments.append(base+[p['name'],p['amount'],b['method'],b['section'],*cells,z.get('basis')])
        for records,dst in [(splits,children),(more.get(c,[]),extra)]:
            used=set()
            for z in records:
                basis=z.get('basis','기존 기준')
                counters[basis]+=1
                ids=[k for x in z['children'] for k in x['cells']]
                assert not used.intersection(ids) and not set(ids).intersection(z['refs']) and len(ids)==len(set(ids))
                used.update(ids)
                if z.get('control'):
                    assert z['control'] not in ids and value(z['control'])==z['subtotal']
                if dst is extra:assert sum(map(value,z['refs']))==z['amount']
                assert sum(map(value,ids))==z['sum'] and abs(z['sum']-z['amount'])<=z['limit']
                for x in z['children']:
                    assert sum(map(value,x['cells']))==x['amount']
                    dst.append(base+[z['parent'],basis,z['amount'],z['sum'],z['status'],x['name'],x['amount'],' '.join(x['cells']),z['section']])
    def write(name,h,rows):
        with (out/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            wr=csv.writer(f);wr.writerow(['코드','기업','접수번호','원문']+h.split());wr.writerows(rows)
    write('company','상태 누적기준원 외부매출합원 차이원 사업부수',companies)
    write('segments','사업부 외부매출원 방법 구간 직접금액원 직접셀 총매출원 총액셀 내부거래원문부호원 내부셀 세분화',segments)
    for name,rows in [('children',children),('more',extra)]:
        write(name,'사업부 기준 대조액원 하위합원 검산 하위항목 금액원 근거셀 구간',rows)
    print(len(e),len(segments),counters,Counter(x[5] for x in children),Counter(x[4] for x in companies))
if __name__=='__main__':export(root/sys.argv[1])
