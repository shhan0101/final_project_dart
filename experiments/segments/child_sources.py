"""Cache candidate XML grids for one-level breakdown. Only frozen extraction + DART."""
from code765 import root,read,sha,save
from table_search50 import Filing,flat
from sales_paths import enrich
from concurrent.futures import ProcessPoolExecutor
import sys,re
def cache(args):
    w,c,digest=args
    dst=w/'subsegments'/'grids'/(c+'.json')
    p=w/'output'/dst.name
    assert sha(p)==digest
    a=read(p)
    if not a['rows']:return 0
    f=Filing(c,a['receipt'],extra_revenue=True)
    assert f.sha==a['sha']
    chosen={r.get('table',a['table']) for r in a['rows']}
    grids={}
    for tid,t in f.tables.items():
        h=flat(t.text[:190])
        if tid not in chosen:
            if not re.search('사업부|매출유형|품목|주요제품|사업구분|영업부문|보고부문|제품과용역|사업군|사업분야|제품명|부문별',h):continue
            if not re.search('매출|영업수익|수익|품목|주요제품',h+flat(t.pre[-80:])):continue
            if re.search('생산능력|생산실적|수주총액|수주잔고|매입유형|판매경로|주요고객|투자대상|가격변동|연구개발비|매출채권|재고자산',h):continue
            if not t.unit:continue
            if a['statement']['scope']=='연결' and ('별도기준' in flat(t.pre[-75:]) or (t.section.startswith('N') and '연결' not in f.sections['N0'][0])):continue
        height=len(t.grid)
        if not t.cells:continue
        grids[tid]=dict(cells=t.cells,height=height,unit=a['unit'] if tid in chosen else t.unit,section=f.sections[t.section][0],pre=t.pre[-130:],spans={k:{k1:v for k1,v in m.items() if k1 in ('ROWSPAN','COLSPAN','ACONTEXT')} for k,m in t.meta.items()})
    assert chosen<=set(grids)
    enrich(a,grids)
    save(dst,dict(a=a,grids=grids))
    return len(grids)
if __name__=='__main__':
    w=root/sys.argv[1]
    (w/'subsegments'/'grids').mkdir(parents=True,exist_ok=True)
    man=read(w/'manifest.json')
    with ProcessPoolExecutor(4) as pool:
        counts=list(pool.map(cache,[(w,c,h) for c,h in man.items()],chunksize=4))
    print(len(counts),sum(bool(n) for n in counts),sum(counts))
