"""Expand child search to other XML tables using segment-level anchors."""
from child_check import *
from code765 import xml,sha
from table_search50 import Table,clean
from concurrent.futures import ProcessPoolExecutor
from bisect import bisect_right
def collect(args):
    w,c,parents=args
    src=read(w/'subsegments/grids'/(c+'.json'));a=src['a']
    dst=w/'segment_scan/grids'/(c+'.json')
    todo=[r for r in parents if r['status']=='세부 금액 미확보']
    src['orig']=list(src['grids'])
    if not todo:save(dst,src);return 0
    p=xml/c/(a['receipt']+'.xml')
    assert sha(p)==a['sha']
    s=p.read_text(encoding='utf-8-sig')
    titles=[(m.start(),clean(m[1])) for m in re.finditer(r'<TITLE\b[^>]*>(.*?)</TITLE>',s,re.S)]
    starts=[t[0] for t in titles]
    sep=s.find('AASSOCNOTE="D-0-3-4-0"')
    end=s.find('AASSOCNOTE="D-0-3-6-0"',sep)
    keys={parentkey(r['parent']) for r in todo}
    q=SCALES[a['unit']]
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',s,re.S),1):
        tid='T'+str(i)
        if tid in src['grids'] or '<TR' not in m[0]:continue
        if a['statement']['scope']=='연결' and sep>0 and sep<m.start()<end:continue
        pre=clean(s[max(0,m.start()-1400):m.start()])[-160:]
        title=titles[max(0,bisect_right(starts,m.start())-1)][1] if titles else ''
        t=Table(i,m[0],'',pre,'')
        if not t.unit:continue
        h=flat(pre[-75:]+t.text[:200])
        if not re.search('매출|수익|품목|주요제품|사업부문|보고부문|제품과용역',h+flat(title)):continue
        if re.search('매출채권|가격변동|수주잔고|개발비|생산능력|원재료|재고자산|USD|천달러|매입유형',h):continue
        nums=re.findall(r'(?<![\d,])\d[\d,]*(?![\d,])',t.text)
        u=SCALES[t.unit]
        vals=[int(x.replace(',',''))*u for x in nums if len(x)<25]
        hit=any(abs(v-r['amount'])*2<=q*len(r['refs'])+u for v in vals for r in todo)
        if not hit and not any(k in norm(t.text) for k in keys if k and k!='기타'):continue
        height=len(t.grid)
        if not t.cells:continue
        src['grids'][tid]=dict(cells=t.cells,height=height,unit=t.unit,section=title,pre=pre,spans={k:{k1:v for k1,v in x.items() if k1 in ('ROWSPAN','COLSPAN','ACONTEXT')} for k,x in t.meta.items()})
    save(dst,src)
    return len(src['grids'])-len(src['orig'])
if __name__=='__main__':
    w=root/sys.argv[1];before=read(w/'subsegments/result.json')
    (w/'segment_scan/grids').mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(4) as ex:print(sum(ex.map(collect,[(w,c,r) for c,r in before.items()],chunksize=5)))

