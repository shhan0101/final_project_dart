"""Full structural group sums against frozen parent amounts, never subset search."""
from child_check import *
from pathlib import Path
BLOCK=re.compile('주요매출처|거래처|매출처|판매유형|요약재무정보|가격변동|주요고객|생산능력|생산실적|판매경로|원재료|자산의|매출채권|영업외|금융수익|수주잔고|법인세|투자현황|매입유형|지역별|인식시점|이전시기|지리적|지역합계|시점에|기간에걸쳐|환율|USD|계약잔액|수익인식|종속기업명|감가상각누계액')
INVALID=re.compile('^별첨$|홍콩|대만|베트남|^Local$|고객과의계약|고객으로|영업이익|이익|원가|영업비용|총매출|상각비|자산|수주|이자비용|매입|순매출액|내부매출|부문간|외부매출|내부거래|외부고객|부문수익|비용|판매경로|감가|국내|해외|내수|수출|특정매입|지역|^조정|^수익$|고객[ABC]|제품과용역|회계처리|임직원|판매량|판매수량|단일시점|수익합계|이전하는|수행의무|연결조정|미주|유럽|유형자산|^총계|소계|합계|^당반기|^전반기|^제[0-9]|^20[12]')
def key(n):return re.sub(r'(\(주\d+\)|\(\*\d*\)|사업부문|사업부|부문|본부)$','',norm(n))
def process(src,rs):
    a=src['a'];q=SCALES[a['unit']]
    todo=[r for r in rs if r['status']=='세부 금액 미확보']
    if not todo:return []
    found=defaultdict(list);stats=defaultdict(set)
    for tid,b in src['grids'].items():
        g=grid(b);u=b['unit'];unit=SCALES[u];v=g.val
        header=flat(''.join(list(b['cells'].values())[:14]))
        ctx=flat(b['pre'][-85:]+b['section'])
        if BLOCK.search(header+ctx) or not re.search('매출|수익|주요제품|품목|주요서비스',header+ctx):continue
        if '연결'==a['statement']['scope'] and re.search('별도기준|별도재무|개별기준|지배기업의주요',ctx):continue
        vals={k:amount(g,k,u) for k in b['cells'] if re.search(r'[0-9]',v(k))}
        vals={k:z for k,z in vals.items() if z!=None and not re.search('^PFY|dHYA_|dHYQ_|dTQQ_',b['spans'][k].get('ACONTEXT',''))}
        if len(vals)<2:continue
        text={k:key(s) for k,s in b['cells'].items() if k not in vals and s}
        for r in todo:
            target=r['amount'];refs=set(r['refs']);name=r['parent'];p=key(name.split(' / ')[-1])
            named={k for k,n in text.items() if n==p and p and p not in ('기타','기타사업','공통','제품','상품')}
            def hit(x):return near(x,target,(unit+q*len(refs))//2)
            anchors={k for k,num in vals.items() if hit(num)}
            if src.get('expand'):
                def canonical(x):
                    return re.sub(r'(?:사업부문|사업부|사업|부문|본부|분야|부|등)\Z','',re.sub(r'\(주\d*\)|\(\*\d*\)|[·ㆍ/&,]|및','',norm(x)))
                alias=canonical(name)
                if len(alias)>=2 and alias not in ('기타','공통','전체','제품','상품','제조','서비스'):
                    named.update(k for k,v0 in text.items() if canonical(b['cells'][k])==alias)
            if not named and not anchors:continue
            if any(tid+':'+k not in refs for k in anchors):stats[name].add('다른 금액 셀')
            if named:stats[name].add('명칭')
            def offer(seq,mode,anchor='',strong=False):
                if len(seq)<2:return
                ids=[tid+':'+k for l,k in seq]
                if len(set(ids))!=len(ids) or tid+':'+anchor in ids:return
                if set(ids)&refs and set(ids)!=refs:return
                s=sum(vals[k] for l,k in seq)
                bound=min((len(ids)*unit+len(refs)*q)//2,target//1000)
                if abs(s-target)>bound:return
                if anchor and not near(s,vals[anchor],(len(ids)+1)*unit//2):return
                parts=group([(b['cells'][l],tid,k,vals[k]) for l,k in seq])
                if len([x for x in parts if x['amount']>0])<2:return
                if any(INVALID.search(flat(x['name'])) or not good(x['name']) or x['amount']<0 or key(x['name'])==p for x in parts):return
                if anchor:
                    ctrl=tid+':'+anchor;sub=vals[anchor];limit=min((len(ids)+1)*unit//2,sub//1000)
                elif not set(ids)&refs and len(refs)==1:
                    ctrl=next(iter(refs));sub=target;limit=bound
                else:ctrl='';sub=target;limit=bound
                z=dict(r,table=tid,section=b['section'],axis=mode,children=parts,adjust=[],sum=s,delta=s-target,unit=unit,limit=limit,newTable=tid not in src['orig'],link=strong)
                if not strong:z['status']='명칭 확인 필요'
                elif ctrl:z['status']='동일 표 검산' if ctrl.startswith(tid+':') else '다른 표 검산'
                elif not set(ids)&refs:z['status']='사업부 합산 대조'
                else:z['status']='구성 합산만'
                if ctrl:
                    z.update(control=ctrl,subtotal=sub,difference=s-sub,controlSection=src['grids'][ctrl.split(':')[0]]['section'])
                found[name].append(z)
            def current(k):
                y,x=pos(k)
                h=''.join(v(l) for l in g.head(y,x)[:5])
                if re.search('3개월|반기|1분기|2분기|전분기|전기|전년|202[0-5]|비율|비중|수량|원가',h):return False
                if 'CFY2026dTQA' in b['spans'][k].get('ACONTEXT',''):return True
                return bool(re.search('2026|당분기|3분기|누적',h) or re.search('당분기|2026년3분기',ctx) or any(s.startswith(tid+':') and pos(s.split(':')[1])[1]==x for s in refs))
            def vertical(keys,x,mode,anchor,strong,axis=0):
                seq=[]
                for i in keys:
                    k=g.at(i,x)
                    if k not in vals or pos(k)!=(i,x) or vals[k]==0:continue
                    path=g.left(i,x)
                    if any(total.fullmatch(v(l)) or v(l).endswith('소계') for l in path):continue
                    if axis:l=g.at(i,axis)
                    else:l=next((l for l in reversed(path) if l not in named and good(v(l)) and not INVALID.search(v(l))),None)
                    if not l:return
                    seq.append((l,k))
                offer(seq,mode,anchor,strong)
            for k in anchors:
                if not current(k):continue
                y,x=pos(k);left=g.left(y,x);head=g.head(y,x)
                top=any(l in named for l in head)
                lab=''.join(v(l) for l in left)
                if not re.search('매출|수익|합계|소계|총계|계$',lab):continue
                if top or any(total.fullmatch(v(l)) for l in left) or '수익합계' in lab:
                    before=list(range(1,y));after=list(range(y+1,g.h+1))
                    for block in (before,after):
                        if len(block)<2:continue
                        vertical(block,x,'사업부 열 전체' if top else '표 합계 기준',k,top or ((len(p)>=3 and p in norm(b['pre'][-70:]) or len(p)>=2 and p+'사업부문' in norm(b['pre'][-70:])) and p!='기타사업'))
                        if top:
                            for h in left:
                                sub=[i for i in block if h in g.left(i,x)]
                                if len(sub)>=2:vertical(sub,x,'수익 합계 하위 행',k,True)
            if src.get('expand'):
                # Partition by a segment cell and a single lower dimension. No partial sums.
                for l in named:
                    row,col=pos(l)
                    cols=[j for j in g.cols if g.at(row,j)==l]
                    ys=[i for i in g.rows if g.at(i,col)==l]
                    if len(cols)>=2:
                        for i in g.rows:
                            if i<=row:continue
                            k0=g.at(i,cols[0])
                            if not k0 or not re.search('매출|수익',flat(''.join(v(p0) for p0 in g.left(i,cols[0])))):continue
                            for sub in range(row+1,i):
                                seq=[]
                                for j in cols:
                                    k=g.at(i,j);child=g.at(sub,j)
                                    if k not in vals or not current(k) or not vals[k]:continue
                                    if not child or '합계' in v(child) or total.fullmatch(v(child)):continue
                                    if not good(v(child)) or INVALID.search(v(child)) or v(child) in ('내부','외부','국외','계속영업','중단영업'):break
                                    seq.append((child,k))
                                else:offer(seq,'가로 하위 열 합산','',True)
                    if len(ys)>=2:
                        for j in range(col+2,min(18,g.w)+1):
                            active=[i for i in ys if g.at(i,j) in vals and current(g.at(i,j))]
                            if len(active)<2:continue
                            for sub in range(col+1,j):
                                hdr=''.join(v(g.at(y,sub)) for y in range(1,min(row,4)))
                                if not re.search('품목|제품|매출|유형|구분|사업|용역|상품',hdr) or re.search('업체|상표|회사|판매경로|매출처|거래처|법인|용도',hdr):continue
                                seq=[]
                                for i in active:
                                    child=g.at(i,sub);k=g.at(i,j)
                                    if not child or not good(v(child)):continue
                                    if any(total.fullmatch(v(g.at(i,m))) for m in range(sub+1,j)):
                                        seq.append((child,k))
                                offer(seq,'하위 항목 소계 합산','',True)
                    if row<=8:
                        for j in cols:
                            for sub in range(1,j):
                                levels=defaultdict(list)
                                for i in range(row+1,g.h+1):
                                    k=g.at(i,j);child=g.at(i,sub)
                                    if k not in vals or not current(k) or not child or not vals[k]:continue
                                    groupkey=tuple(g.at(i,n0) for n0 in range(1,sub))
                                    levels[groupkey].append((child,k))
                                for groupkey,seq in levels.items():
                                    grouptext=''.join(v(x) for x in groupkey)
                                    if not re.search('매출|수익|제품과용역|판매',grouptext) or re.search('지역|시점|고객별|영업외|비용|이익|원가',grouptext):continue
                                    if any(re.search('판매량|거래처|관계자|조정|내부|비중|수출|내수|국외|지역|총계',v(l2)) for l2,k2 in seq):continue
                                    offer(seq,'주석 하위 행 합산','',True)
            # One complete merged parent block, with or without an explicit subtotal.
            for l in named:
                i,j=pos(l)
                ys=[y for y in g.rows if g.at(y,j)==l]
                if len(ys)<2:continue
                for x in range(j+2,min(18,g.w)+1):
                    keys=[g.at(y,x) for y in ys if g.at(y,x) in vals]
                    if len(keys)<2 or not current(keys[0]):continue
                    anchor=next((k for k in keys if k in anchors and any(total.fullmatch(v(z)) for z in g.left(*pos(k)))), '')
                    for col in range(j+1,x):
                        labels=[v(g.at(y,col)) for y in range(1,min(i,5))]
                        if any(re.search('용도|브랜드|상표|회사|업체|대상|법인|거래처|고객',z) for z in labels):continue
                        if not any(re.search('구분|품목|종류|유형|사업|상품|제품|서비스|수익|매출',z) for z in labels):continue
                        vertical(ys,x,'사업부 묶음 전체',anchor,True,col)
    return [(r,found[r['parent']],stats[r['parent']]) for r in todo]
if __name__=='__main__':
    w=root/sys.argv[1];dest=w/'segment_scan';base=read(w/'subsegments/result.json')
    results={};stats=Counter()
    for c,rs in base.items():
        src=read(dest/'grids'/(c+'.json'));groups=process(src,rs)
        for r,opts,flags in groups:
            stats[tuple(sorted(flags))]+=1
            if opts:
                results.setdefault(c,{})[r['parent']]=opts
    save(dest/'candidates.json',results)
    print(stats,len(results),sum(map(len,results.values())))

