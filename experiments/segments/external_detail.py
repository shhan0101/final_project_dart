"""Run independent parent searches against both external and original amounts."""
from segment_groups import process
from child_check import *
from concurrent.futures import ProcessPoolExecutor
def main(args):
    w,c,e,orig=args
    a=read(w/'output'/(c+'.json'))
    grids=read(w/'external/grids'/(c+'.json'))
    old=w/'segment_scan/grids'/(c+'.json')
    if old.exists():
        for k,b in read(old)['grids'].items():
            if k not in grids:grids[k]=b
    def run(targets,u):
        active={tid:b for tid,b in grids.items() if not re.search('고객별|고객과의계약잔액|지역에대한공시|고객집중|거래처별|생산시설|재고자산|주당이익|채권|차입금|재무상태표|영업외|중단영업|관계자거래|매출처별|원재료|생산능력|종속기업에대한요약|가격변동|자산의|판매경로',flat(b['pre'][-76:]+b['section'])) and not re.search('영업외|고객별|지역합계|국가별|주요고객|인식시점|이전시기|자산총계|차입금',flat(''.join(list(b['cells'].values())[:20])))}
        for b in active.values():
            b['spans']={k:v for k,v in b['spans'].items()}
        src=dict(a=dict(a,unit=u),grids=active,expand=True,orig=[])
        return process(src,targets) if targets else []
    def chosen(opts,used):
        for z in sorted(opts,key=lambda z:(z['link'],bool(z.get('control')),z['delta']==0,len(z['children'])),reverse=True):
            if not z['link'] or z['adjust'] or z['status']=='구성 합산만':continue
            if any(re.search('주요매출처|자회사|관계사|국가별|지배기업|종속회사|현금흐름|판매경로|내부거래|수익인식|가동률|취득|매입|국내|지역|해외|온라인|오프라인|수출|내수|원가|전분기|별도기준',flat(x['name'])) for x in z['children']):continue
            cells={k for x in z['children'] for k in x['cells']}
            if cells&used:continue
            used.update(cells);return z
    def make(p,gross=False):
        refs=[e['table']+':'+s[0] for s in ([p['gross']] if gross else [p['direct']] if p['direct'] else [p['gross'],p['internal']])]
        return dict(parent=p['name'],amount=p['gross'][1] if gross else p['amount'],refs=refs,status='세부 금액 미확보')
    if e:
        used=set()
        for gross in [False,True]:
            ps=[p for p in e['parts'] if p['amount']>0 and (not gross or (p['gross'] and p['internal'] and p['internal'][1] and p['gross'][1]>p['amount'] and not p.get('split')))]
            for p,(target,opts,flags) in zip(ps,run([make(p,gross) for p in ps],e['unit'])):
                z=chosen(opts,used)
                if z:
                    z['basis']='총액만' if gross else '외부금액 대조'
                    p['split']=z
                if not gross:p['search']=sorted(flags)
    used={k for z in orig if z.get('control') for x in z['children']+z['adjust'] for k in x['cells']}
    candidate=[]
    for target,opts,flags in run([z for z in orig if z['status']=='세부 금액 미확보'],a.get('unit','원')):
        z=chosen(opts,used)
        if z:candidate.append(z)
    return c,e,candidate
if __name__=='__main__':
    w=root/sys.argv[1];dest=w/'external'
    e=read(dest/'confirmed.json');orig=read(w/'segment_scan/result.json')
    tasks=[(w,c,e.get(c),orig.get(c,[])) for c in orig if e.get(c) or orig.get(c)]
    new={};cand={}
    with ProcessPoolExecutor(4) as pool:
        for c,z,x in pool.map(main,tasks,chunksize=4):
            if z:new[c]=z
            if x:cand[c]=x
    save(dest/'strict.json',new);save(dest/'more.json',cand)
    print(len(new),Counter(p.get('split',{}).get('basis') for b in new.values() for p in b['parts']),len(cand),sum(map(len,cand.values())))

