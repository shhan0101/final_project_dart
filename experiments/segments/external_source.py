"""Search all Q3 tables in the current filing only. Do not read an answer key."""
from code765 import root,read,sha,xml,save,sys
from table_search50 import Table,clean,flat
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
import re
def source(args):
    w,c,h=args
    p=w/'output'/(c+'.json')
    assert sha(p)==h
    a=read(p);dest=w/'external/grids'/p.name
    if not a.get('receipt'):return 0
    raw=(xml/c/(a['receipt']+'.xml')).read_bytes()
    assert sha(xml/c/(a['receipt']+'.xml'))==a['sha']
    s=raw.decode('utf-8-sig')
    titles=[(m.start(),clean(m[1])) for m in re.finditer(r'<TITLE\b[^>]*>(.*?)</TITLE>',s,re.S)]
    starts=[t[0] for t in titles]
    sep=s.find('AASSOCNOTE="D-0-3-4-0"');end=s.find('AASSOCNOTE="D-0-3-6-0"',sep)
    grids={}
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',s,re.S),1):
        if '<TR' not in m[0] or not re.search('매출|부문|수익|품목|영업수|외부고객|Revenue|매 출|내부거래|제품명|상품명',m[0]):continue
        if a['statement']['scope']=='연결' and 0<sep<m.start()<end:continue
        pre=clean(s[max(m.start()-1800,0):m.start()])[-240:]
        title=titles[max(0,bisect_right(starts,m.start())-1)][1] if titles else ''
        t=Table(i,m[0],'',pre,'')
        if not t.unit:continue
        h=flat(t.text)
        if not re.search('부문|영업수익|매출액|외부고객|내부거래|내부매출|제품매출|매출유형|주요제품|품목|수익합계|제품과용역|순매출|수익의구분',h):continue
        if not re.search(r'\d,\d{3}|\d{4,}',h):continue
        if len(h)>50000 or re.search('채권연령|재고자산평가|현금흐름표|주당이익|금융부채의만기|주석번호',h[:100]):continue
        height=len(t.grid)
        if not t.cells:continue
        grids[t.id]=dict(cells=t.cells,height=height,unit=t.unit,section=title,pre=pre,spans={k:{z:v for z,v in attr.items() if z in ('ACONTEXT','ROWSPAN','COLSPAN','ACODE')} for k,attr in t.meta.items()})
    save(dest,grids)
    return len(grids)
if __name__=='__main__':
    w=root/sys.argv[1];(w/'external/grids').mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(4) as ex:
        print(sum(ex.map(source,[(w,c,h) for c,h in read(w/'manifest.json').items()],chunksize=4)))

