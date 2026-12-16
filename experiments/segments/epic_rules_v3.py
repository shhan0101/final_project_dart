"""Offline 2026Q3 gross-first experiment. Epic values are used only for evaluation."""
from collections import defaultdict, Counter
from decimal import Decimal
import csv
import re

import epic_diagnosis as trial
import compare_epic as source
from epic_rules_v2 import pair, choose, corrected, report
from gross_hierarchy import split

OUT = source.root / 'rule_v3'


def mirrored(t, target):
    """Operating segments and reconciliation items with matching columns."""
    g=t['g']
    for y,items in t['r']:
        if not y or not re.search('매출|수익',g[y][0]) or re.search('원가|이익|비용|비율',g[y][0]):
            continue
        cols=[x for _,x,*_ in items]
        if cols and len(cols)%2==0 and cols[-1]+cols[0]==len(g[y])-1 and trial.num(g[y][-1]) is not None:
            cols.append(len(g[y])-1)
            items=items+[['',cols[-1],int(trial.num(g[y][-1])*t['u'])]]
        if len(cols)<7 or len(cols)%2!=1 or cols!=sorted(set(cols)):
            continue
        size=(len(cols)-3)//2
        if not all(len(row)>max(cols) for row in g[:y]):
            continue
        if not any('영업부문' in row[cols[0]] and '조정' in row[cols[size+1]] for row in g[:y]):
            continue
        for row in reversed(g[:y]):
            h=[trial.compact(row[x]) for x in cols]
            if h[:size]!=h[size+1:-2] or not all('합계' in h[i] for i in (size,-2,-1)):
                continue
            v=[item[2] for item in items]
            adj=v[size+1:-2]
            if (sum(v[:size])!=v[size] or sum(adj)!=v[-2] or v[size]+v[-2]!=v[-1]
                    or v[-2]>=0 or any(x>0 for x in adj)):
                continue
            z=trial.hit(t,h[:size],v[:size],[a[0] for a in items[:size]],'주석 부문별 조정 전',target,v[-2])
            if z:
                yield dict(z,offsets=adj)
                break


def subtotal(t,target):
    """Normalize a two-row period header before validating each parent and its children."""
    g=t['g']
    if not g or t['n']:
        return
    res=split(t,target)
    col=next((i for i,v in enumerate(g[0]) if trial.compact(v)=='매출액'),None)
    if not res and len(g)>2 and trial.compact(g[0][0])=='사업부문':
        cols=[i for i,x in enumerate(g[0]) if '2026' in x and '3분기' in x and i<len(g[1]) and g[1][i]=='금액']
        if len(cols)!=1 or cols[0]<2 or trial.compact(g[0][cols[0]-1])!='품목':
            return
        col=cols[0]
        grid=[['사업부문','품목','매출액'],['','','']]
        for row in g[2:]:
            if len(row)<=col:
                return
            name=trial.compact(row[0])
            if name=='합계':
                continue
            grid.append(['합계' if name=='합계(내부거래제거후)' else name,row[col-1],row[col]])
        # Preserve actual grid row numbers for the evidence links.
        grid=[grid[0]]+grid[2:]
        res=split(dict(t,g=grid),target)
        if res:
            gross,parts,*tail=res
            res=({s:(v,i+1) for s,(v,i) in gross.items()},
                 {s:[(p,v,i+1) for p,v,i in rows] for s,rows in parts.items()},*tail)
    if res:
        gross,parts,_,adj,_=res
        z=trial.hit(t,list(gross),[v for v,i in gross.values()],
                    [f'grid{i}:{col+1}' for v,i in gross.values()],'사업부 소계',target,adj)
        if z:
            return dict(z,parts=parts)


def three_rows(t,target):
    """Require the same cumulative columns and identities on all three revenue rows."""
    grid=t['g']
    tagged=dict(t['r'])
    for y,items in tagged.items():
        if y+1 not in tagged or y+2 not in tagged:
            continue
        title,inside,outside=[trial.compact(row[0]) for row in grid[y:y+3]]
        if not ('총' in title and '매출' in title and ('내부' in inside or '부문간' in inside) and '외부' in outside):
            continue
        cols=[a[1] for a in items]
        if not cols or any([a[1] for a in tagged[j]]!=cols for j in (y+1,y+2)):
            continue
        for h in reversed(grid[:y]):
            if len(h)<=max(cols):
                continue
            keep=[i for i,x in enumerate(cols) if '조정' not in h[x]]
            if any(row[i][2] for row in (items,tagged[y+1],tagged[y+2]) for i in set(range(len(cols)))-set(keep)):
                continue
            gross,internal,external=[[tagged[j][i][2] for i in keep] for j in (y,y+1,y+2)]
            internal=list(map(abs,internal))
            if not all(g-i==e for g,i,e in zip(gross,internal,external)):
                continue
            z=trial.hit(t,[h[cols[i]] for i in keep],gross,[items[i][0] for i in keep],
                        '주석 총매출·내부·외부',target,-sum(internal))
            if z:
                yield dict(z,internal=internal,external=external)
                break


def vertical(t,target):
    """Vertical segment table with explicitly positive eliminations."""
    g=t['g']
    if not g or not any('내부거래 제거액' in str(row) for row in g):
        return
    for x,label in enumerate(g[0]):
        if label not in ('수익','매출액') or x<2 or any(len(r)<=x for r in g):
            continue
        rows=[(i,r,trial.num(r[x])) for i,r in enumerate(g[1:],2)]
        if any(v is None for _,_,v in rows):
            continue
        def block(keyword):
            return [(r[x-1],int(v*t['u']),i) for i,r,v in rows if keyword in r[1]]
        a,b=block('영업부문'),block('중요한 조정사항')
        if len(a)<3 or [r[0] for r in a]!=[r[0] for r in b] or '합계' not in a[-1][0]:
            continue
        if any(sum(v for _,v,_ in group[:-1])!=group[-1][1] for group in (a,b)):
            continue
        if any(v<0 for _,v,_ in b) or '합계' not in g[-1][0]:
            continue
        if abs(a[-1][1]-b[-1][1]-rows[-1][2]*t['u'])>t['u']:
            continue
        z=trial.hit(t,[n for n,_,_ in a[:-1]],[v for _,v,_ in a[:-1]],
                    [f'grid{i}:{x+1}' for _,_,i in a[:-1]],'주석 세로형 내부거래 제거',target,-b[-1][1])
        if not z and abs(rows[-1][2]*t['u']-target)*2<=t['u'] and abs(a[-1][1]-b[-1][1]-target)<=t['u']:
            z=trial.hit(t,[n for n,_,_ in a[:-1]],[v for _,v,_ in a[:-1]],
                        [f'grid{i}:{x+1}' for _,_,i in a[:-1]],'주석 세로형 내부거래 제거(반올림)',a[-1][1]-b[-1][1],-b[-1][1])
            if z:
                z['gap']=a[-1][1]-b[-1][1]-target
        if z:
            yield dict(z,internal=[v for _,v,_ in b[:-1]],offsets=[-v for _,v,_ in b[:-1]])


def other_notes(d):
    """A reconciliation may be in its own table, or repeated once per segment."""
    target=d['main']
    entries=[]
    for t in d['t']:
        if not t['n'] or '전분기 (' in t['p'][-30:]:
            continue
        yield from vertical(t,target)
        for y,items in t['r']:
            if trial.compact(t['g'][y][0]) in ('수익','영업수익','매출액','수익(매출액)'):
                entries.append((t,y,items))
    for t,y,items in entries:
        if len(items)<2:
            continue
        cols=[x for _,x,*_ in items]
        headers=[list(map(trial.compact,h)) for h in t['g'][:y] if len(h)>max(cols) and not h[0]]
        if not headers or not any('부문' in ''.join(h) for h in headers):
            continue
        if any('지역' in ''.join(h) for h in headers):
            continue
        vs=[a[2] for a in items]
        refs=[a[0] for a in items]
        if len(items)%3==0 and len(items)>=6:
            for h in headers:
                if not all(h[x] in ('영업부문','외부매출액') and re.search('내부매출|조정|제거',h[b]) and '합계' in h[e]
                           for x,b,e in zip(cols[::3],cols[1::3],cols[2::3])):
                    continue
                for row in reversed(headers):
                    groups=[(row[x],v,i,e,ref) for x,v,i,e,ref in zip(cols[::3],vs[::3],vs[1::3],vs[2::3],refs[::3])
                            if '합계' not in row[x]]
                    if not groups or any(v+i!=e or i>0 for _,v,i,e,_ in groups):
                        continue
                    names,gross,adj,net,cells=map(list,zip(*groups))
                    z=trial.hit(t,names,gross,cells,'주석 부문별 3열 검산',target,sum(adj))
                    if not z and len(groups)*3==len(vs)-3 and '합계' in row[cols[-1]] and (
                            sum(gross)==vs[-3] and sum(adj)==vs[-2] and abs(sum(net)-vs[-1])<=t['u']
                            and abs(vs[-1]-target)*2<=t['u'] and abs(sum(net)-target)<=t['u']):
                        z=trial.hit(t,names,gross,cells,'주석 부문별 3열 검산(반올림)',sum(net),sum(adj))
                        if z:
                            z['gap']=sum(net)-target
                    if z:
                        z['offsets']=adj
                        if '내부매출' in h[cols[1]]:
                            z['internal']=[-i for i in adj]
                        yield z
                        break
        if min(vs)<0 or sum(vs)<=target:
            continue
        for other,j,adjust in entries:
            if len(adjust)!=2 or adjust[0][2]!=sum(vs) or adjust[1][2]>=0:
                continue
            x,b=adjust[0][1],adjust[1][1]
            if not any(len(h)>b and h[x]=='영업부문' and '조정' in h[b] for h in other['g'][:j]):
                continue
            for h in reversed(headers):
                names=[h[x] for x in cols]
                if any(re.search('시점|기간에걸쳐|지역|전분기|국내|해외',s) for s in names):
                    continue
                z=trial.hit(t,names,vs,refs,f"주석 조정표 T{other['k']} 대조",target,adjust[1][2])
                if z:
                    yield z
                    break


def prefer_product(group,d):
    # Identical amount cells can have both a product and a description.
    tables={t['k']:t for t in d['t']}
    for z in group:
        if not z['kind'].startswith('본문'):
            continue
        grid=tables[z['table']]['g']
        for col,title in enumerate(grid[0]):
            if trial.compact(title)!='품목':
                continue
            if all(re.fullmatch(r'grid\d+:\d+',ref) and grid[int(ref[4:].split(':')[0])-1][col]==name
                   for ref,name in zip(z['refs'],z['names'])):
                return [u for u in group if u==z or u['table']!=z['table'] or u['refs']!=z['refs']]
    return group


def select(meta, rows):
    code=meta['종목코드']
    d=trial.data[code]
    target=d['main']
    if not target:
        return None,'연결 기준액 없음'
    names=[r['segment'] for r in rows]
    multi=bool(rows and names!=['단일부문'])
    if multi and rows[0]['basis'] in ('net_interest','including_intersegment'):
        return None,''
    if not multi:
        parents=[z for t in d['t'] if (z:=subtotal(t,target))]
        if len(parents)==1:
            return parents[0],'하위 합계와 사업부 소계 검산'
    group=trial.candidates(meta)
    mirror=[z for t in d['t'] if t['n'] for z in mirrored(t,target)]
    triples=[z for t in d['t'] if t['n'] for z in three_rows(t,target)]
    for pool in (triples,mirror,[z for z in group if z['adjust']<0]):
        eligible=[]
        for z in pool:
            if multi:
                links=pair(meta['기업'],names,z['names'])
                if len(names)!=len(z['names']) or any(j is None for j,_ in links):
                    continue
                z=dict(z)
                for k in ('values','refs','names','offsets','internal','external'):
                    if k in z:
                        z[k]=[z[k][j] for j,_ in links]
                if any(v<int(r['amount_krw']) for v,r in zip(z['values'],rows)):
                    continue
                z['names']=names
            if not any(all(old.get(k)==z.get(k) for k in ('names','values','adjust','offsets','internal','external')) for old in eligible):
                eligible.append(z)
        item,_=choose(eligible,code)
        if item:
            return item,'조정 전 합계 검산'
    if multi:
        return None,''
    item,reason=choose(group,code)
    if item is None and reason=='동순위 복수 후보':
        item,reason=choose(prefer_product(group,d),code)
    if item is None:
        unique={}
        for z in other_notes(d):
            unique.setdefault((tuple(z['names']),tuple(z['values']),z['adjust']),z)
        candidates=list(unique.values())
        # Prefer a coarser table only when the other table splits exactly one parent.
        if len(candidates)==2:
            parent,child=sorted(candidates,key=lambda u:len(u['names']))
            coarse=set(zip(parent['names'],parent['values']))
            fine=set(zip(child['names'],child['values']))
            if len(coarse-fine)==1 and len(fine-coarse)>1 and sum(v for _,v in fine-coarse)==next(iter(coarse-fine))[1]:
                candidates=[parent]
        return choose(candidates,code)
    return item,reason

def export(filename, records):
    with (OUT/filename).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def run() -> tuple[list[dict],list[dict]]:
    OUT.mkdir(exist_ok=True)
    products=[]
    weights={r['cell_id']:r for r in source.read('rule_v2/base/segment_weights.csv')}
    raw=source.load()
    reports=source.read('rule_v2/base/filings.csv')
    assert len(raw)==len(reports)==200 and {a['code'] for a in reports}==set(raw)
    by=defaultdict(list)
    for t in source.read('rule_v2/base/segment_revenues.csv'):
        by[t['receipt']].append(t)
    summary=[]; details=[]
    previous={(r['종목코드'],r['공시명'],r['에픽명']):r for r in source.read('rule_v2/matches.csv')}
    for a in reports:
        c=a['code']; n=a['company']; receipt=a['receipt']
        meta={'종목코드':c,'기업':n,'접수번호':receipt}
        rows=by[receipt]
        source.verify(rows,receipt)
        assert all(r['xml']==int(r['amount_krw']) for r in rows)
        names=[r['segment'] for r in rows]
        base=[int(r['amount_krw']) for r in rows]
        w=[weights[r['cell_id']] for r in rows]
        target=trial.data[c]['main'] or int(a['statement_krw'] or 0)
        values=base[:]
        cells=[r['cell_id'].split(':',1)[1] for r in rows]
        status='기존 추출' if rows else '미확정'
        basis=rows[0]['basis'] if rows else ''
        adjustment=grant=None
        change=''
        internal=[None]*len(names)
        external=[int(r['external_krw']) if r['external_krw'] else None for r in w]
        offsets=[None]*len(names)
        item,selection=select(meta,rows)
        if basis=='external' and all(r['gross_krw'] and r['internal_krw'] for r in w):
            gross=[int(r['gross_krw']) for r in w]
            inside=[int(r['internal_krw']) for r in w]
            k=int(cells[0].split(':')[0][1:])
            table=next(t for t in trial.data[c]['t'] if t['k']==k)
            grants=[int(trial.num(row[-1])*table['u']) for row in table['g']
                    if '정부보조금으로부터의 수익' in row[0] and trial.num(row[-1]) is not None]
            subsidy=[sum(int((trial.num(row[x]) or 0)*table['u']) for row in table['g']
                         if '정부보조금으로부터의 수익' in row[0]) for x in range(2,len(rows)+2)]
            if sum(base)+sum(grants)==target and sum(subsidy)==sum(grants) and all(
                    g-i==e+s for g,i,e,s in zip(gross,inside,base,subsidy)):
                grant=sum(grants)
                adjustment=-sum(inside)
                values=gross
                internal=inside
                external=base[:]
                cells=[r['source_cells'] for r in w]
                change='총매출과 내부매출 검산'
                basis='GROSS'
                item=None
        if item:
            if not rows or names==['단일부문']:
                status='세부 후보' if rows else '추가 후보'
                base=[None]*len(item['names'])
                external=base[:]
                internal=base[:]
            if basis=='external':
                external=base[:]
            names=item['names']
            values=item['values']
            cells=[f"T{item['table']}:{ref}" for ref in item['refs']]
            internal=item.get('internal',internal)
            external=item.get('external',external)
            offsets=item.get('offsets',[None]*len(names))
            adjustment=item['adjust'] or None
            basis='GROSS' if adjustment and adjustment<0 else 'EXTERNAL' if '외부' in item['kind'] else 'UNKNOWN'
            if basis=='EXTERNAL':
                external=values[:]
            selection+=' · '+item['kind']
            if values!=base and status=='기존 추출':
                change=selection
            for seg,children in item.get('parts',{}).items():
                for prod,val,i in children:
                    products.append(dict(**meta,부문=seg,제품=prod,금액원=val,위치=f"T{item['table']}:grid{i}"))
        elif basis=='including_intersegment':
            basis='GROSS'
            label,net=corrected(rows,target)
            if label=='외부매출 행':
                external=net
                internal=[v-e for v,e in zip(values,external)]
            elif label:
                offsets=[e-v for e,v in zip(net,values)]
        elif names==['단일부문']:
            status='단일 유지'
        denom=sum(values)
        if basis=='GROSS' and target and denom+max([int(r['scale']) for r in rows] or [0])<target and not item:
            basis='REVIEW'
            selection='부문합계가 연결액 미만'
        if basis=='GROSS' and adjustment is None and target and denom>target:
            adjustment=target-denom
            selection='연결 차액 역산'
        basis={'reported':'UNKNOWN','external':'EXTERNAL','net':'NET','net_interest':'NET_INTEREST'}.get(basis,basis)
        if basis=='EXTERNAL':
            external=values[:]
        # Epic is used only after the DART-only selection above.
        ep=[t for t in source.parts(raw[c]) if not re.search('조정|제거|내부거래|중단영업', t[0]) and not t[0].startswith('(')]
        labels=[t[0] for t in ep]
        aliases={'효성중공업':{'건설업':'건설'},'녹십자':{'기타영업부문':'기타','의약품등제조및판매':'의약품 제조 및 판매'}}
        normalized=[aliases.get(n,{}).get(x,x).replace(' 外',' 외') for x in names]
        matched=pair(n,normalized,labels)
        matched=[(j,'표기 정규화' if j is not None and names[i]!=normalized[i] else how)
                 for i,(j,how) in enumerate(matched)]
        used=set();comp=good=0
        for i,(j,how) in enumerate(matched):
            if j is not None:
                used.add(j)
            val=source.ytd(ep[j]) if j is not None else None
            mark=source.verdict(values[i],val)
            comp+=int(val is not None)
            good+=int(mark in ('일치','0.1% 이내'))
            prior=previous.get((c,names[i],labels[j] if j is not None else ''))
            other=None
            why=''
            if val is not None and mark not in ('일치','0.1% 이내'):
                choices=[('외부매출 근접',external[i]),
                         ('조정 후 근접',values[i]+offsets[i] if offsets[i] is not None else None),
                         ('기존 표 근접',int(prior['규칙원']) if prior else None)]
                for note,amount in choices:
                    if amount is not None and source.verdict(amount,val) in ('일치','0.1% 이내'):
                        other=amount
                        why=note
                        break
                if not why and len(names)>len(labels) and len(labels)==sum(idx is not None for idx,_ in matched):
                    combined=values[i]+sum(values[k] for k,(idx,_) in enumerate(matched) if idx is None)
                    if source.verdict(combined,val) in ('일치','0.1% 이내'):
                        why='미연결 공시행 합산 시 근접'
                        other=combined
                if not why:
                    why='범위 검토' if '기타' in names[i] and len(names)!=len(labels) else '차이 검토'
            details.append(dict(**meta,상태=status,공시명=names[i],에픽명=labels[j] if j is not None else '',
                         연결근거=how,기준=basis,원문위치=cells[i],기존원=base[i],규칙원=values[i],
                         에픽원=val,차액원=source.diff(values[i],val),금액판정=mark,
                         비교메모=why,참고금액원=other,총매출원=values[i] if basis=="GROSS" else None,내부매출원=internal[i],외부매출원=external[i],
                         부문조정원=offsets[i],분모원=denom,비중=Decimal(values[i])/denom if denom>0 and basis!="REVIEW" else None))
        assert len(used)==sum(j is not None for j,_ in matched)
        full=bool(names) and len(used)==len(names)==len(ep)
        name_result='전체 대응' if full else '일부 대응' if used else '대응 없음' if names and ep else '자료 부족'
        summary.append(dict(**meta,상태=status,선택=selection,기준변경=change,명칭판정=name_result,
                            공시행=len(names),에픽행=len(ep),명칭연결=len(used),금액비교=comp,근접=good,
                            전행근접=bool(full and good==len(names)),미연결에픽=' · '.join(v for j,v in enumerate(labels) if j not in used),
                            기준=basis,분모원=denom or None,정부보조금원=grant,연결원=target,후보조정원=adjustment,기존사유=a['reason']))
    export('review.csv',[r for r in details if r['비교메모'] or not r['에픽명'] or r['기준']=='REVIEW'])
    if products:
        export('products.csv',products)
    export('summary.csv',summary)
    export('matches.csv',details)
    return summary,details


if __name__=='__main__':
    summary,details=run()
    report(summary,details,OUT)
    print(Counter(a['기준'] for a in summary))
    print(sum(bool(a['금액비교']) for a in summary),sum(a['금액비교'] for a in summary),sum(a['근접'] for a in summary),sum(a['전행근접'] for a in summary))

