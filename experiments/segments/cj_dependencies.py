"""Offline pilot: read the direct parent from the child's own current consolidated note."""
import re,csv,graphlib
from cj_child_pilot import sample,load,dest,save,flat,read
def canonical(s):
    return re.sub(r'주식회사|\(주\)|㈜','',flat(s)).replace('씨제이','CJ').upper()
def extract(f):
    found=set()
    for t in f.tables.values():
        if not t.section.startswith('N') or '연결' not in f.sections[t.section][0] or 'CFY2026dTQA' not in t.ctx:continue
        if '특수관계자' not in t.text or '매출' not in t.text:continue
        _=t.grid
        for k,v in t.cells.items():
            if flat(v) not in ('지배기업','최상위지배기업'):continue
            i,j=map(int,re.findall(r'\d+',k))
            name=t.cells.get(f'R{i}C{j+1}','')
            if name:found.add((flat(v),name,t.id,k))
    return sorted(found)
def main():
    names={c:read(dest/f'{c}_parent.json')['company'] for c in sample}
    names['001040']='CJ'
    index={canonical(v):k for k,v in names.items()}
    assert len(index)==len(names)
    deps={'001040':set()};evidence=[];unresolved=[]
    for c in sample:
        if not c.isdigit():unresolved.append(names[c]);continue
        a,f=load(c)
        matches=extract(f)
        direct={canonical(name) for kind,name,_,_ in matches if kind=='지배기업'}
        if len(direct)!=1 or next(iter(direct)) not in index:unresolved.append(names[c]);continue
        parent=index[next(iter(direct))]
        deps.setdefault(parent,set()).add(c)
        deps.setdefault(c,set())
        for kind,name,table,k in matches:evidence.append([names[c],kind,name,table,k,a['receipt']])
    sorter=graphlib.TopologicalSorter(deps);sorter.prepare()
    layers=[]
    while sorter.is_active():
        ready=sorted(sorter.get_ready());layers.append([names[c] for c in ready]);sorter.done(*ready)
    result=dict(period='2026Q3',layers=layers,unresolved=unresolved,evidence=evidence)
    save(dest/'dependencies.json',result)
    print(result)
if __name__=='__main__':main()
