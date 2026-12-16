"""One level of detail. Never combine arbitrary subsets or mix gross and external parents."""
from segment_groups import *
from external_q3 import valid_period
from anchor_source import parents
from code765 import xml,sha
from table_search50 import Table

def alias(s):
    return re.sub(r'사업부문|사업부|사업|부문|본부|분야|등$|[·ㆍ/&,]|및|\(주\d*\)|\(\*\d*\)','',norm(s))
def search(a,rs,grids):
    candidates=defaultdict(list)
    for tid,b in grids.items():
        u=b['unit'];unit=SCALES[u];g=grid(b);v=g.val
        h=flat(''.join(list(b['cells'].values())[:15]))
        ctx=flat(b['section']+b['pre'][-90:])
        if re.search('지역별|주요고객|고객별|지역에대한|지역합계|지역구분|인식시점|이전시기|기간에걸쳐|한시점에|판매경로|채권|가격변동|생산능력|매출원가명세|별도기준|특수관계|매출처|금융자산|재무상태표|현금흐름|계약잔액|재고자산|원재료|중단영업',h+ctx):continue
        if not re.search('매출|수익|품목|주요제품|제품과용역|제품및서비스',h+ctx):continue
        vals={k:amount(g,k,u) for k in b['cells'] if re.search('[0-9]',v(k))}
        vals={k:x for k,x in vals.items() if x is not None and x and valid_period(b,g,k)}
        for anchor,sub in vals.items():
            if sub<=0:continue
            match=[r for r in rs if near(sub,r['amount'],(unit+SCALES[r['unit']]*len(r['refs']))//2)]
            if len(match)!=1:continue
            r=match[0];name=r['parent'];target=r['amount'];refs=r['refs']
            y,x=pos(anchor);left=g.left(y,x);head=g.head(y,x)
            labels=''.join(map(v,left+head))
            if re.search('이익|손실|원가|비용|내부거래|부문간|총자산|채무|부채|비중|전분기|3개월|2025|전기|수량',labels):continue
            if not (re.search('매출|수익|합계|총계|소계',labels) or any(total.fullmatch(v(l)) for l in left+head)):continue
            if not (b['spans'][anchor].get('ACONTEXT') or re.search('2026|당분기|당기|누적|3분기',labels+ctx) or tid+':'+anchor in refs):continue
            p=alias(name.split(' / ')[-1]);ctrl=tid+':'+anchor
            if ctrl not in refs:r.setdefault('hits',[]).append(ctrl)
            def offer(seq,axis,context):
                if len(seq)<2:return
                ids=[tid+':'+k for l,k in seq]
                if len(ids)!=len(set(ids)) or set(ids)&set(refs) or ctrl in ids:return
                s=sum(vals[k] for l,k in seq)
                bound=(len(ids)+1)*unit//2
                if not near(s,sub,bound) or not near(s,target,(len(ids)*unit+len(refs)*SCALES[r['unit']])//2):return
                items=group([(b['cells'][l],tid,k,vals[k]) for l,k in seq])
                if len(items)<2 or any(not good(z['name']) or INVALID.search(flat(z['name'])) or z['amount']<=0 or alias(z['name'])==p or re.search(r'본사소재지|국가|외국|㈜|\(주\)|주식회사|\bLtd\b|\bLLC\b|시장부문|판매처|회사명|법인명|온라인|오프라인|조정|^계$|거래처|거래유형|^국외|종속기업|매출처|유동|시점|시기|%|^[0-9,.-]+$',flat(z['name'])) for z in items):return
                linked=any(alias(k)==p or len(p)>=3 and p in alias(k) or len(alias(k))>=3 and alias(k) in p for k in context if k) and p not in ('기타','공통','제품','상품')
                candidates[name].append(dict(parent=name,amount=target,refs=refs,control=ctrl,subtotal=sub,table=tid,section=b['section'],sum=s,delta=s-target,axis=axis,children=items,unit=unit,link=linked,status='소계·명칭' if linked else '소계 대조'))
            for vertical in [True,False]:
                idx=y if vertical else x
                length=g.h if vertical else g.w
                def at(i):return g.at(i,x) if vertical else g.at(y,i)
                def path(i):return g.left(i,x) if vertical else g.head(y,i)
                for block in [range(1,idx),range(idx+1,length+1)]:
                    rows=[i for i in block if at(i) in vals and pos(at(i))==((i,x) if vertical else (y,i))]
                    if len(rows)<2:continue
                    groups={tuple(rows)}
                    for l in path(idx):
                        if not total.fullmatch(v(l)):groups.add(tuple(i for i in rows if l in path(i)))
                    for rows0 in groups:
                        if len(rows0)<2:continue
                        for col in range(1,x if vertical else y):
                            def child(i):return g.at(i,col) if vertical else g.at(col,i)
                            if vertical and re.search('상표|용도|법인|거래처|회사명|브랜드|업체|대상', ''.join(v(g.at(j,col))for j in range(1,min(rows0[0],5)))):continue
                            context=[v(l) for l in left+head]+[b['pre'][-70:]]
                            for m in range(1,col):
                                common={g.at(i,m) if vertical else g.at(m,i) for i in rows0}
                                if len(common)==1:context.append(v(next(iter(common))))
                            seq=[];sums=[]
                            for i in rows0:
                                l=child(i)
                                if not l:break
                                if total.fullmatch(v(l)):continue
                                k=at(i)
                                if any(total.fullmatch(v(j)) for j in path(i)):sums.append((l,k))
                                else:seq.append((l,k))
                            else:
                                for group0 in [seq,sums]:
                                    offer(group0,'세로 소계' if vertical else '가로 소계',context)
    return candidates

def cells(z):return [k for x in z['children']+z.get('adjust',[]) for k in x['cells']]
def run(w):
    d=w/'anchor';ps=read(d/'parents.json');assert ps==parents(w)
    e=read(w/'external/strict.json');old=read(w/'segment_scan/result.json');more=read(w/'external/more.json')
    for c,rs in ps.items():
        a=read(w/'output'/(c+'.json'));grids=read(d/'grids'/(c+'.json'))
        opts=search(a,rs,grids);used=set()
        for i,r in enumerate(rs):
            if c in e:
                z=e[c]['parts'][i].get('split')
                if z and z['basis']=='총액만':z=None
            else:z=old[c][i]
            if z and z['status'] in ('동일 표 검산','다른 표 검산','사업부 합산 대조'):
                r.update(split=z,state='기존 검산' if z.get('control') else '사업부 합산')
                used.update(cells(z))
        for r in rs:
            if 'split' in r:continue
            opts0=[z for z in opts[r['parent']] if not used.intersection(cells(z))]
            opts0.sort(key=lambda z:(z['link'],z['subtotal']==r['amount'],z['sum']==z['subtotal'],len(z['children'])),reverse=True)
            extra=[z for z in more.get(c,[]) if c not in e and z['parent']==r['parent'] and z['amount']==r['amount'] and not used.intersection(cells(z))]
            if extra or opts0:
                z=(extra or opts0)[0]
                r.update(split=z,state='추가 검산' if z['link'] else '명칭 검토')
                used.update(cells(z))
            elif c not in e and (z:=old[c][rs.index(r)])['status']=='구성 합산만':
                r.update(split=z,state='구성만')
            else:r['state']='미확정'
    save(d/'result.json',ps)
    print(Counter((r['basis']=='original',r['state']) for rs in ps.values() for r in rs))
if __name__=='__main__':run(root/sys.argv[1])
