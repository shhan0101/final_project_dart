"""Q3 pilot. Restore parents by actual merged cell and check signed amounts before reuse."""
from ratio50 import Filing,read,root,flat,number,SCALES,save,run,Path,cf
import re,sys
from collections import defaultdict
dest=Path('results/CJ_2026Q3/child_pilot')
dest.mkdir(parents=True,exist_ok=True)
db=root/'kospi_q3_52s2igp9'
sample=['097950','000120','035760','051500','foodville']
def load(c):
    for path in [db/'output'/f'{c}.json',root/'final'/f'{c}.json']:
        if path.exists():
            a=read(path)
            f=Filing(c,a['receipt'],extra_revenue=True)
            assert a['code']==c and a['sha']==f.sha and a['statement']['scope']=='연결'
            return a,f
    raise LookupError(c)
def cell(t,k):
    _=t.grid
    ctx=t.meta[k].get('ACONTEXT','')
    if ctx and not ctx.startswith('CFY2026dTQA'):raise ValueError(k)
    return int(number(t.cells[k])*SCALES[t.unit])
def signed(t,rows,total):
    assert len(set(r['value'] for r in rows))==len(rows)
    assert all(cell(t,r['value'])==r['krw'] for r in rows)
    return abs(sum(r['krw'] for r in rows)-total)*2<=len(rows)*SCALES[t.unit]
def restore(t,rs):
    # Only group cells belonging to the same physical heading, never text alone.
    groups=defaultdict(list)
    for r in rs:groups[r['label']].append(r)
    return [dict(name=v[0]['name'],krw=sum(x['krw'] for x in v),refs=[x['value'] for x in v],label=k) for k,v in groups.items()]
def schedule(t):
    if not t.unit:return
    _=t.grid
    if not re.search('사업부문|사업부별',flat(t.text[:50])):return
    if not re.search('3분기|2026',flat(t.text[:150])):return
    for j in range(2,7):
        res=[]
        for i in range(2,len(t.grid)+1):
            k=f'R{i}C{j}';l=f'R{i}C1'
            name=flat(t.cells.get(l,''))
            if not name:continue
            try:v=cell(t,k)
            except (KeyError,ValueError):continue
            if name in ('계','합계','총계'):
                if len(res)>=2 and signed(t,res,v):return res,v,k
                break
            res.append(dict(name=name,label=l,value=k,krw=v))
def prepare(c):
    allowed=None
    if c=='foodville':
        a,f=load('001040')
        name='CJ푸드빌'
        allowed={t.id for t in f.tables.values() if name in flat(t.pre).split('[')[-1] and t.section.startswith('II')}
        matches=[(t,schedule(t)) for t in f.tables.values() if t.id in allowed and schedule(t)]
        t,(rs,target,key)=matches[0]
        assert len(matches)>=2 and all([(r['name'],r['krw']) for r in rows]==[(r['name'],r['krw']) for r in rs] and v==target for _,(rows,v,_) in matches)
        basis='모회사 표만'
        original=[m.id for m,_ in matches]
        alt=None
    else:
        a,f=load(c)
        name=a['company'];target=a['statement']['TQA']
        t=f.tables[a['table']];rs=a['rows'];original=[t.id]
        assert signed(t,rs,target)
        alt=None;basis='자체 연결 누적'
        if any(r['krw']<0 and '조정' in r['name'] for r in rs):
            # A single adjustment does not tell us its allocation. Look for a second independent schedule.
            for tab in f.tables.values():
                if not tab.section.startswith('II'):continue
                m=schedule(tab)
                if not m:continue
                other,v,k=m
                if {flat(r['name']) for r in rs if r['krw']>=0}!={flat(r['name']) for r in other}:continue
                if abs(v-target)*2>SCALES[tab.unit] or not signed(tab,other,target):continue
                alt=dict(table=t.id,rows=rs)
                t=tab;rs=other;basis='조정 후 합계 대조';break
    parts=restore(t,rs)
    data=dict(company=name,code=c,receipt=a['receipt'],sha=f.sha,source=original,basis=basis,table=t.id,target=target,parts=parts,alternate=alt,independent=c!='foodville')
    save(dest/f'{c}_parent.json',data)
    ps=[[c,name,basis,'',t.id,'',p['name'],str(p['krw']),'','','',','.join(p['refs'])] for p in parts if '기타' not in flat(p['name']) and p['krw']>0]
    print(name,t.id,len(parts),sum(x['krw'] for x in parts)-target,flush=True)
    run(c,ps=ps,filing=f,company=name,out=dest,allowed=allowed)
if __name__=='__main__':
    with cf.ThreadPoolExecutor(3) as pool:list(pool.map(prepare,sample))
    from cj_child_check import compare
    compare()
