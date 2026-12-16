"""Q3 paired schedules, independently reconciled against the income statement."""
from ratio50_rescan import *
from ratio50_verify import amount,pos
from ratio50 import rows as ledger
def norm(s):return re.sub(r'(사업부문|사업부|부문|사업|등)$','',flat(s).removesuffix('등'))
def detect(t,goal):
    _=t.grid
    v={pos(k):flat(x) for k,x in t.cells.items()}
    def get(y,x):return v.get((y,x),'')
    def key(y,x):return f'R{y}C{x}'
    def num(y,x):return amount(t,key(y,x))
    def verified(data):
        if len(data)<2 or len({norm(a[0]) for a in data})!=len(data):return []
        if any(n<0 or g is not None and g<n for _,n,g,_ in data):return []
        if abs(sum(d[1] for d in data)-goal)*2>len(data)*SCALES[t.unit]:return []
        return data
    txt=flat(t.text)
    if '내부거래제거액' in txt and '중요한조정사항' in txt:
        for (y,j),h in v.items():
            if h not in ('수익','매출액'):continue
            split=next(i for i,x in v if get(i,x)=='중요한조정사항')
            data=[]
            for i in range(y+1,split):
                name=get(i,j-1)
                if not name or '합계' in name:continue
                z,=[u for u,x in v if u>=split and x==j-1 and get(u,x)==name]
                g=num(i,j);elim=num(z,j)
                data.append((name,g-abs(elim),g,[key(i,j),key(z,j)]))
            if verified(data):return data
    if '내부거래조정' in txt or '내부거래제거' in txt:
        for (y,x),h in v.items():
            if h not in ('총부문수익','총매출액','수익','매출액'):continue
            cols=[j for i,j in v if i==y-1 and j>x]
            data=[]
            for j in cols:
                name=get(y-1,j);rep=[z for z in cols if get(y-1,z)==name]
                if len(rep)!=2 or j!=rep[0] or '합계' in name:continue
                g=num(y,j);adj=num(y,rep[1])
                data.append((name,g-abs(adj),g,[key(y,j),key(y,rep[1])]))
            if verified(data):return data
    if '외부매출액' in txt:
        for (y,x),h in v.items():
            if h!='외부매출액':continue
            data=[(get(y-2,j),num(y,j),None,[key(y,j)]) for i,j in v if i==y-1 and get(i,j)=='당3분기' and get(y-2,j) and '합계' not in get(y-2,j)]
            if verified(data):return data
    return []
def refresh(c):
    ps=parents(c)
    if not ps:return []
    f=Filing(c,U[c]['q3'],extra_revenue=True)
    goal=read(W/'output'/(c+'.json'))['statement']['TQA']
    if ps[0][2] in ('별도','외부 검산'):return []
    for k,*_ in read(dest/f'{c}_scan.json')['hits']:
        t=f.tables.get(k)
        if not t or not t.section.startswith('N') or '연결' not in f.sections[t.section][0]:continue
        if not t.unit:
            units=re.findall('단위[:：]?(백만원|천원|억원|원)',flat(t.text[:60]))
            if not units:continue
            t.unit=units[0]
        try:data=detect(t,goal)
        except (KeyError,ValueError,StopIteration):continue
        if not data or len(data)!=len(ps):continue
        if any(norm(x[0])!=norm(r[6]) and not (norm(x[0]) in norm(r[6]) and abs(x[1]-int(r[7]))<1000000) for x,r in zip(data,ps)):continue
        return [k,data]
    return []
if __name__=='__main__':
    changes={}
    for c in codes:
        z=refresh(c)
        if z:changes[c]=z;print(U[c]['name'],z)
    save(dest/'changes.json',changes)
