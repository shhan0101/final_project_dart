"""Reopen source XML and replay every accepted parent / component amount."""
from code765 import root,read,sha,xml,sys
from table_search50 import Table,flat
from verify_selected import won,SCALES
from collections import Counter
import re
def validate(w):
    dest=w/'segment_scan' if (w/'segment_scan/verified.json').exists() else w/'subsegments'
    verified=read(dest/'verified.json')
    n=Counter()
    for c,checks in verified.items():
        src=read(dest/'grids'/(c+'.json'))
        a=src['a'];p=xml/c/(a['receipt']+'.xml')
        assert sha(p)==a['sha']
        tables={}
        for j,match in enumerate(re.finditer(r'<TABLE .*?</TABLE>',p.read_text(encoding='utf-8-sig'),re.S),1):
            if 'T'+str(j) in src['grids']:
                t=Table(j,match[0],'','','');_=t.grid;tables[t.id]=t
        def get(ref):
            tid,k=ref.split(':');t=tables[tid]
            ctx=t.meta[k].get('ACONTEXT','')
            assert not re.search('^PFY|dHYQ_|dTQQ_',ctx) and ('TQA' not in a['statement'] or 'dHYA_' not in ctx),(c,ref,ctx)
            return won(t,k,src['grids'][tid]['unit'])
        used=set()
        for z in checks:
            ids=[k for x in z['children']+z['adjust'] for k in x['cells']]
            assert len(ids)==len(set(ids)) and not used.intersection(ids) and z['control'] not in ids,(c,ids)
            used.update(ids)
            for x in z['children']+z['adjust']:
                assert sum(map(get,x['cells']))==x['amount'],(c,x)
            assert sum(map(get,z['refs']))==z['amount'],(c,z['refs'])
            sub=get(z['control']);s=sum(map(get,ids))
            assert sub==z['subtotal'] and s==z['sum'] and abs(s-sub)<=z['limit'] and abs(s-z['amount'])*1000<=z['amount']
            n['passed']+=1;n['exact']+=int(s==sub);n['child']+=len(z['children']);n['source_cells']+=len(ids)
    print(len(verified),n)
if __name__=='__main__':validate(root/sys.argv[1])
