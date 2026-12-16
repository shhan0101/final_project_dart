from scan_parent import *
from collections import defaultdict
def norm(x):
    x=re.sub(r'\((?:주?\*?\d+|주석\d+)\)','',re.sub(r'\s','',x)).upper()
    return re.sub(r'주식회사|\(주\)|㈜','',x).replace('씨제이','CJ').replace('에스케이','SK').replace('엘지','LG').replace('케이티','KT').replace('에이치디현대','HD현대')
names=defaultdict(set)
for c,r in idx.items():
    for k in ['회사','XML회사']:
        if norm(r[k]):names[norm(r[k])].add(c)
def lookup(x):
    y=names.get(norm(x),set())
    return next(iter(y)) if len(y)==1 else None
def reverse(c):
    raw=(src/idx[c]['경로']).read_bytes()
    a=raw.find(b'AASSOCNOTE="D-0-3-5-0"')
    z=raw.find(b'AASSOCNOTE="D-0-3-6-0"',a)
    found=set()
    if a<0:return c,[]
    s=raw[a:z].decode('utf8','replace')
    for m in re.finditer(r'<TABLE .*?</TABLE>',s,re.S):
        if not re.search('종속기업|종속회사',m[0]):continue
        span=0
        for row in re.findall('<TR\\b.*?</TR>',m[0],re.S):
            if span<=0 and not re.search('종속기업|종속회사',row):continue
            cells=re.findall(r'<T[DHE]\b([^>]*)>(.*?)</T[DHE]>',row,re.S)
            for j,(attr,x) in enumerate(cells):
                if re.fullmatch(r'(?:종속기업|종속회사|연결대상종속기업|종속기업투자주식)(?:\(주?\*?\d+\))?',re.sub(r'\s','',x)):
                    size=re.search(r'ROWSPAN="(\d+)"',attr)
                    span=int(size[1]) if size else 1
                    cells=cells[j+1:]
                    break
            if span>0:
                span-=1
                if not cells:continue
                x=html.unescape(cells[0][1]).strip()
                if len(x)>70:continue
                d=lookup(x)
                if d and d!=c:found.add((d,x))
    return c,sorted(found)
if __name__=='__main__':
    with cf.ThreadPoolExecutor(5) as pool:
        (out/'reverse.json').write_text(json.dumps(dict(pool.map(reverse,idx)),ensure_ascii=False),encoding='utf8')

