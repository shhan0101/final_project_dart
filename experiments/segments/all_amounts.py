"""Scan all filing tables without revenue keyword or explicit subtotal prerequisites."""
from anchor_source import *
from child_check import pos,defaultdict,Counter
from verify_selected import won
from bisect import bisect_left
def scan(args):
    w,c,rs,q=args
    a=read(w/'output'/(c+'.json'));p=xml/c/(q+'.xml')
    assert a['receipt']==q and a['sha']==sha(p)
    s=p.read_text(encoding='utf-8-sig')
    titles=[(m.start(),clean(m[1])) for m in re.finditer(r'<TITLE\b[^>]*>(.*?)</TITLE>',s,re.S)]
    starts=[t[0] for t in titles]
    sep=s.find('AASSOCNOTE="D-0-3-4-0"');end=s.find('AASSOCNOTE="D-0-3-6-0"',sep)
    targets=sorted((r['amount'],j,SCALES[r['unit']]*len(r['refs'])) for j,r in enumerate(rs) if r['amount']>0)
    nums=[x[0]for x in targets];counts=Counter();tables={}
    for i,m in enumerate(re.finditer(r'<TABLE\b[^>]*>.*?</TABLE>',s,re.S),1):
        counts['tables']+=1
        if '<TR' not in m[0]:continue
        pre=clean(s[max(m.start()-1800,0):m.start()])[-240:]
        t=Table(i,m[0],'',pre,'')
        try:u=scale(t)
        except ValueError:continue
        counts['unit']+=1;unit=SCALES[u]
        if not nums or not re.search('[0-9]',t.text):continue
        height=len(t.grid);lines=defaultdict(list);matches=[]
        for k,v in t.cells.items():
            if not v or not re.search('[0-9]',v):continue
            try:n=won(t,k,u)
            except (ArithmeticError,ValueError):continue
            y,x=pos(k)
            if n:
                lines['V',x].append((k,n));lines['H',y].append((k,n))
                if n>0:
                    for target,j,precision in targets:
                        if near(n,target,(unit+precision)//2):matches.append([j,'cell',[k],n])
        for (axis,_),line in lines.items():
            if len(line)<2:continue
            # All contiguous positive ranges, never arbitrary subsets. Defer scope and period to review.
            prefix=[0];start=0
            for idx,(_,n) in enumerate(line):
                prefix.append(prefix[-1]+max(n,0))
                if n<0:start=idx+1;continue
                if idx<=start:continue
                for target,j,precision in targets:
                    if prefix[-1]-prefix[start]<target*.999:break
                    pt=bisect_left(prefix,prefix[-1]-target,start,idx)
                    for left in (pt-1,pt):
                        if left<start or left>=idx:continue
                        val=prefix[-1]-prefix[left]
                        if near(val,target,((idx-left+1)*unit+precision)//2):
                            matches.append([j,axis,[k for k,v in line[left:idx+1]],val])
        if not matches:continue
        counts['hit_tables']+=1
        title=titles[max(0,bisect_right(starts,m.start())-1)][1] if titles else ''
        tables[t.id]=dict(cells=t.cells,unit=u,height=height,section=title,pre=pre,separate=a['statement']['scope']=='연결' and 0<sep<m.start()<end,spans={k:{z:v for z,v in attr.items() if z in ('ACONTEXT','ROWSPAN','COLSPAN','ACODE')} for k,attr in t.meta.items()},matches=matches)
    save(w/'anchor/full'/(c+'.json'),tables)
    return counts
if __name__=='__main__':
    w=root/sys.argv[1];dest=w/'anchor/full';dest.mkdir(exist_ok=True)
    u=read(w/'universe.json');rs=read(w/'anchor/result.json')
    totals=Counter()
    with ProcessPoolExecutor(5) as pool:
        for x in pool.map(scan,[(w,c,a,u[c]['q3']) for c,a in rs.items()],chunksize=2):totals.update(x)
    save(w/'anchor/all_stats.json',totals);print(totals)
