"""Index filing-only description tables, keeping XML coordinates."""
from code765 import root,xml,sha,read,save
from table_search50 import clean,flat,Table
from concurrent.futures import ProcessPoolExecutor
from bisect import bisect_right
import re,sys
def index(args):
    w,c,q=args
    a=read(w/'output'/(c+'.json'))
    p=xml/c/(q+'.xml')
    assert q==a['receipt'] and sha(p)==a['sha']
    s=p.read_text(encoding='utf-8-sig')
    titles=[(m.start(),clean(m[1])) for m in re.finditer(r'<TITLE\b[^>]*>(.*?)</TITLE>',s,re.S)]
    starts=[x[0]for x in titles]
    tabs={};sections={}
    for j,(start,title) in enumerate(titles):
        if re.search('사업의개요|주요제품|매출및수주|사업의내용|주요상품|영업의현황|기타참고|연구개발|생산설비|위험관리',flat(title)):
            sections[j]=[title,clean(s[start:starts[j+1] if j+1<len(starts) else None])]
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',s,re.S),1):
        j=bisect_right(starts,m.start())-1
        title=titles[j][1] if j>=0 else ''
        txt=clean(m[0]);short=flat(txt[:500])
        if not re.search('품목|주요제품|주요상품|주요사업|제품명|상표|용도|서비스명|주요재화|제품및서비스|제품군|사업내용|제품종류|제품설명|주요생산|주요영업|부문별제품',short):continue
        t=Table(i,m[0],'','','')
        h=len(t.grid)
        if not h or not t.cells:continue
        tabs[t.id]=dict(section=title,cells=t.cells,spans={k:{key:x for key,x in v.items()if key in ('ROWSPAN','COLSPAN')} for k,v in t.meta.items()},height=h)
    save(w/'keywords/cache'/(c+'.json'),dict(tabs=tabs,sections=sections,receipt=q))
    return len(tabs)
if __name__=='__main__':
    w=root/sys.argv[1];(w/'keywords/cache').mkdir(parents=True,exist_ok=True)
    u=read(w/'universe.json');ps=read(w/'anchor/parents.json')
    with ProcessPoolExecutor(5)as pool:print(sum(pool.map(index,[(w,c,u[c]['q3'])for c in ps],chunksize=3)))
