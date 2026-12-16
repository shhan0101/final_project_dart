"""Index Q3 filing tables by frozen segment amounts, without section keywords."""
from external_source import *
from child_check import SCALES,near
from verify_selected import scale
def parents(w):
    e=read(w/'external/strict.json')
    base=read(w/'segment_scan/result.json')
    result={}
    for c,old in base.items():
        if c in e:
            b=e[c]
            rows=[dict(parent=p['name'],amount=p['amount'],refs=[b['table']+':'+x[0] for x in ([p['direct']] if p['direct'] else [p['gross'],p['internal']])],basis=b['method'],unit=b['unit']) for p in b['parts']]
        elif old:
            unit=read(w/'output'/(c+'.json'))['unit']
            rows=[dict(parent=r['parent'],amount=r['amount'],refs=r['refs'],basis='original',unit=unit) for r in old]
        else:continue
        result[c]=rows
    return result
def index(args):
    w,c,rs=args
    a=read(w/'output'/(c+'.json'))
    path=xml/c/(a['receipt']+'.xml')
    assert a['receipt']==read(w/'universe.json')[c]['q3'] and sha(path)==a['sha']
    s=path.read_text(encoding='utf-8-sig')
    titles=[(m.start(),clean(m[1])) for m in re.finditer(r'<TITLE\b[^>]*>(.*?)</TITLE>',s,re.S)]
    starts=[t[0] for t in titles]
    sep=s.find('AASSOCNOTE="D-0-3-4-0"');end=s.find('AASSOCNOTE="D-0-3-6-0"',sep)
    grids={};n=0
    targets=[(r['amount'],SCALES[r['unit']]*len(r['refs'])) for r in rs if r['amount']>0]
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',s,re.S),1):
        if '<TR' not in m[0] or (a['statement']['scope']=='연결' and 0<sep<m.start()<end):continue
        n+=1
        pre=clean(s[max(m.start()-1800,0):m.start()])[-240:]
        t=Table(i,m[0],'',pre,'')
        try:u=scale(t)
        except ValueError:continue
        unit=SCALES[u]
        nums=set(re.findall(r'[0-9]+(?:\.[0-9]+)?',t.text.replace(',','')))
        if not any(near(round(float(x)*unit),amt,(unit+q)//2+1) for x in nums if len(x)<23 for amt,q in targets):continue
        title=titles[max(0,bisect_right(starts,m.start())-1)][1] if titles else ''
        h=len(t.grid)
        if t.cells:grids[t.id]=dict(cells=t.cells,height=h,unit=u,section=title,pre=pre,spans={k:{z:v for z,v in attr.items() if z in ('ACONTEXT','ROWSPAN','COLSPAN','ACODE')} for k,attr in t.meta.items()})
    save(w/'anchor/grids'/(c+'.json'),grids)
    return n,len(grids)
if __name__=='__main__':
    w=root/sys.argv[1];(w/'anchor/grids').mkdir(parents=True,exist_ok=True)
    result=parents(w);save(w/'anchor/parents.json',result)
    with ProcessPoolExecutor(5) as pool:
        print(len(result),list(map(sum,zip(*pool.map(index,[(w,c,rs)for c,rs in result.items()],chunksize=2)))))
