"""Strict segment external revenue layer. Only source XML, no external benchmarks."""
from child_check import *
from code765 import sha
from collections import defaultdict
EX=re.compile(r'외부(?:고객|거래처|거래)?(?:과의계약에서생기는|으로부터의?|으로의?|에대한|에의|에|와의)?(?:영업)?(?:매출액?|수익)|대외매출')
IN=re.compile(r'부문간(?:내부)?(?:매출액?|수익|거래|제거한금액)|내부(?:고객|거래|영업)?(?:매출액?|수익)|내부거래제거')
GROSS=re.compile(r'^(?:총|부문별|총부문|부문|전체|영업|총영업|영업부문)?(?:매출액?|수익|영업수익)(?:\(매출액\))?$')
skip=re.compile(r'단위[:：]|^미배분|^연결후|^연결금액|^연결매출|^조정후|합계|소계|조정|제거|상계|내부거래|^계$|^총계|^총액|^전체|^전사|부문계|^연결$|^별도$|^외부고객|^제품과용역$|^중단영업|^장부금액|부문의합계|기업전체|^구분$|^당기$|^당분기$|^전분기$|^영업부문$|^보고부문$|^부문$|^사업부문$|^금액$|^누적$|^3개월$|^매출액$|^제\d+기|^20\d\d')
bad=re.compile(r'지역합계|지역별|지리적|지역에대한공시|주요고객|고객별|거래처별|수익인식시점|국가별|기간에걸쳐|한시점에|외부고객[1-9A-Z]|매출채권|영업외수익|전분기\(단위|전기\(단위|USD')
country=re.compile(r'^(국내|국외|내수|수출|한국|중국|미국|아시아|유럽|남미|북미|미주|아프리카|대한민국|일본|동남아|아메리카|대만|외국|본사소재지국가)(지역|시장|부문|사업|내사업|사업부문)?$')
def metric(s):
    s=re.sub(r'\((?:주|\*)\d*\)|^[-①②③ⅠⅡ.]+','',flat(s))
    s=re.sub(r'^\d+\.','',s).rstrip(':：')
    if len(s)>38 or re.search('손익|이익|비용|비중|대한기술|설명|%|이상|원가|합계|할인',s):return ''
    if s in ('외부거래','외부영업수익','외부고객') or EX.search(s):return 'external'
    if s in ('내부거래','내부거래조정','부문간내부거래','부문간거래액','내부거래액') or IN.search(s):return 'internal'
    if s=='부문총매출액' or GROSS.fullmatch(s):return 'gross'
    if s in ('순매출액','순매출','순영업수익'):return 'net'
    return ''
def valid_period(b,g,k):
    ct=b['spans'][k].get('ACONTEXT','')
    if ct:return ct.startswith('CFY2026dTQA')
    i,j=pos(k)
    h=''.join(g.val(p) for p in g.head(i,j)[:5])
    return not re.search('3개월|전기|전년|전분기|반기|2025|1분기|2분기|비율|비중',h)
def scan(a,tid,b):
    target=a['statement']['TQA'];unit=SCALES[b['unit']]
    cells=b['cells'];header=flat(''.join(list(cells.values())[:20]));context=flat(b['pre'][-70:]+' '+b['section'])
    if bad.search(header+context) or ('연결'==a['statement']['scope'] and re.search('별도기준|별도재무|개별기준',context)):return []
    met={k:metric(s) for k,s in cells.items() if len(s)<50 and re.search('매출|수익|거래|제거|외부고객',flat(s))}
    met={k:m for k,m in met.items() if m}
    if re.search('(?:국내사업|한국내사업|한국사업부).*(?:해외사업|미국내사업|중국내사업|베트남내사업)',header) or '판매경로' in header:return []
    if not {'external','internal'}&set(met.values()):return []
    g=grid(b);v=g.val;rows=defaultdict(lambda:defaultdict(list));cands=[]
    def label(path):
        for l in reversed(path):
            if not v(l) or skip.search(v(l)) or l in met or len(v(l))>60 or re.match(r'^[0-9,.\-]+$',v(l)):continue
            return l
    def put(group,l,m,k):
        if not l or l in met or k not in cells or not valid_period(b,g,k):return
        x=amount(g,k,b['unit'])
        if x is None:return
        name=cells[l]
        if skip.search(v(l)) or country.fullmatch(v(l)) or len(name)>70:return
        rows[group][norm(name)].append((name,m,k,x,l))
    for mk,m in met.items():
        y,x=pos(mk)
        if m=='internal' and '제거한금액' in v(mk):continue
        # Revenue metrics on rows. A subordinate segment header may repeat below a dedicated elimination heading.
        for j in range(x+1,g.w+1):
            k=g.at(y,j)
            if not k or pos(k)!=(y,j):continue
            above=g.head(y,j);left=g.left(y,j)
            if any('합계' in v(l) or '소계' in v(l) for l in above[-1:]):continue
            if not any('합계' in v(l) or '소계' in v(l) for l in left):
                ll=label([l for l in left if pos(l)[1]<x])
                if ll:put(('stack',j),ll,m,k)
            if y>=2:
                ll=label(above)
                if ll:
                    imp=any('부문간제거한금액' in v(l) or '내부매출액'==v(l) for l in above)
                    if imp and m=='external':
                        put(('elim',y),ll,'internal',k)
                    elif not imp and m=='external':
                        put(('elim',y),ll,'gross',k)
                    put(('across',),ll,'internal' if imp and m=='gross' else m,k)
                    put(('line',y),ll,'internal' if imp and m=='gross' else m,k)
        # Revenue metrics on columns, segment names on rows.
        if y<=7:
            for i in range(y+1,g.h+1):
                k=g.at(i,x)
                if not k or pos(k)!=(i,x):continue
                left=g.left(i,x)
                if any('합계' in v(l) or '소계' in v(l) for l in left):continue
                ll=label(left)
                if ll:
                    put(('down',),ll,m,k)
                    put(('col',x),ll,m,k)
    for axis,groups in rows.items():
        # A single sign convention per table, including negative balancing segments.
        for method,sign in [('external',0),('net',0),('derived',-1),('derived',1)]:
            if method=='net' and 'internal' not in met.values():continue
            parts=[]
            for items in groups.values():
                seen=defaultdict(dict)
                for name,m,k,num,l in items:seen[m][k]=(num,l)
                def single(m):
                    if len(seen[m])!=1:return None
                    k,(num,l)=next(iter(seen[m].items()))
                    return [k,num,l]
                gross=single('gross');internal=single('internal');direct=single(method)
                if direct and gross and gross[0]==direct[0]:gross=None
                if direct and internal and internal[0]==direct[0]:internal=None
                if internal and gross and gross[0]==internal[0]:continue
                if method=='derived':
                    if not gross or not internal:continue
                    if gross[0]==internal[0]:continue
                    x=gross[1]+sign*internal[1];l=gross[2]
                else:
                    if not direct:continue
                    x=direct[1];l=direct[2]
                if x<0:break
                if direct and gross and internal and abs(abs(gross[1]-x)-abs(internal[1]))>2*unit:break
                if method=='derived' and not internal[1] and not gross[1]:continue
                parts.append(dict(name=cells[l],label=l,amount=x,direct=direct,gross=gross,internal=internal))
            else:
                if len(parts)<2 or sum(p['amount']>0 for p in parts)<2:continue
                used=[v[0] for r in parts for v in ([r['direct']] if r['direct'] else [r['gross'],r['internal']])]
                if len(set(used))!=len(used):continue
                total=sum(r['amount'] for r in parts)
                if not near(total,target,unit*len(used)//2):continue
                if method=='net' and not all(p['gross'] and p['internal'] for p in parts):continue
                polarity=table_sign(parts,unit)
                if polarity is None:continue
                if method=='derived' and polarity!=sign:continue
                if method=='derived' and not any(p['internal'][1] for p in parts):continue
                score=(method=='external',method=='net',-unit,len(parts),sum(bool(p['internal']) for p in parts),sum(bool(p['gross']) for p in parts))
                cands.append(dict(table=tid,section=b['section'],method=method,axis=axis,parts=parts,total=total,delta=total-target,score=score,unit=b['unit']))
    return cands
def table_sign(parts,unit):
    both=[p for p in parts if p['gross'] and p['internal']]
    if not both:return 0
    signs=[s for s in (-1,1) if all(abs(p['gross'][1]+s*p['internal'][1]-p['amount'])*2<=3*unit for p in both)]
    if not signs:return None
    if len(signs)==2 and any(p['internal'][1] for p in both):return 0
    return signs[0]

def run(w,output=None,replay=None):
    dest=w/'external';results={};stats=Counter()
    for c,h in read(w/'manifest.json').items():
        path=w/'output'/(c+'.json')
        assert sha(path)==h
        if replay and (replay/(c+'.json')).exists():path=replay/(c+'.json')
        a=read(path)
        if not a.get('statement',{}).get('TQA'):continue
        allopts=[]
        for tid,b in read(dest/'grids'/(c+'.json')).items():
            allopts+=scan(a,tid,b)
        if allopts:
            best=max(allopts,key=lambda o:o['score'])
            if sum(bool(re.search(r'㈜|주식회사|\(주\)|\bCo\.|\bLtd\b',p['name'],re.I)) for p in best['parts'])>len(best['parts'])/2:continue
            results[c]=best;stats[best['method']]+=1
    from revenue_pair import enrich
    for entry in results.values():
        enrich(entry)
    save(output or dest/'confirmed.json',results);print(stats,sum(len(r['parts']) for r in results.values()))
if __name__=='__main__':run(root/sys.argv[1])

