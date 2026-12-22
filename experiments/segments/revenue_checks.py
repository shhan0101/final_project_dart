"""Apply only attributable disclosure adjustments. Never use evaluation data."""
import re
from collections import Counter
from theme_ledger import check

def norm(v):
    return re.sub(r'\s+', '',v)

def cells(ref,table=''):
    result=[]
    for k,h in re.findall(r'(?:(T\d+):)?(R\d+C\d+)',ref):
        table=k or table
        result.append(table+':'+h)
    return result or [ref]

def paired(p,adj,tables):
    # Both leaf headers must agree. The second block must explicitly be adjustments.
    if norm(p['name'])!=norm(adj['name']) or len(p['refs'])!=1:return False
    a=cells(p['refs'][0],p['table'])
    b=cells(adj['ref'])
    if len(a)!=1 or len(b)!=1:return False
    ka,_,ha=a[0].partition(':')
    kb,_,hb=b[0].partition(':')
    if ka!=kb or ka not in tables or ha==hb:return False
    from ratio50_verify import amount,pos
    t=tables[ka]
    try:
        if amount(t,ha)!=p['won'] or amount(t,hb)!=adj['won']:return False
        ay,ax=pos(ha);by,bx=pos(hb)
    except (ValueError,KeyError,ArithmeticError,TypeError):return False
    if ay!=by and ax!=bx:return False
    def header(y,x):
        for cell,v in t.cells.items():
            r,c=pos(cell)
            meta=t.meta.get(cell,{})
            if r<=y<r+int(meta.get('ROWSPAN',1)) and c<=x<c+int(meta.get('COLSPAN',1)):
                return norm(v)
        return ''
    for j in range(1,ay if ay==by else ax):
        l,r=(header(j,ax),header(j,bx)) if ay==by else (header(ay,j),header(by,j))
        if re.search('조정|제거|상계',r) and not re.search('조정|제거|상계',l):
            for i in range(j+1,ay if ay==by else ax):
                u,v=(header(i,ax),header(i,bx)) if ay==by else (header(ay,i),header(by,i))
                if u==v==norm(p['name']):return True
    return False

def plan(ctx,tables):
    parents=ctx['parents']
    used=Counter(c for p in parents for ref in p['refs'] for c in cells(ref,p['table']))
    if any(v>1 for v in used.values()):raise ValueError('duplicate parent cell')
    assignments={p['id']:[] for p in parents}
    unassigned=[];already=[]
    seen=set()
    for a in ctx['adjustments']:
        refs=set(cells(a['ref']))
        if seen & refs:raise ValueError('duplicate adjustment')
        seen.update(refs)
        if refs & used.keys():
            if any(p.get('net')==p['won'] and refs.issubset({c for ref in p['refs'] for c in cells(ref,p['table'])}) for p in parents):
                already.append(a);continue
            raise ValueError('adjustment overlaps revenue')
        matches=[p for p in parents if paired(p,a,tables)]
        if len(matches)==1:
            p=matches[0]
            if p.get('net')==p['won'] or p['basis'] in ('외부 명시','외부 검산'):
                already.append(a)
            else:assignments[p['id']].append(a)
        else:unassigned.append(a)
    orphan=sum(a['won'] for a in unassigned)
    items=[]
    for p in parents:
        links=assignments[p['id']]
        delta=sum(a['won'] for a in links)
        value=p['won']+delta
        if value<0:raise ValueError('negative adjusted parent')
        basis='부문 조정 후' if links else p['basis']
        if orphan and not links and basis in ('조정 포함','보류'):basis='조정 전 · 미배분'
        items.append(dict(id=p['id'],name=p['name'],basis=basis,source_basis=p['basis'],
                          raw=p['won'],net=value,delta=delta,links=links,refs=p['refs'],
                          gross=p.get('gross'),external=p.get('net')))
    parent_total=sum(p['net'] for p in items)+orphan
    return dict(items=items,unassigned=unassigned,orphan=orphan,already=already,
                parent_total=parent_total,allocated=sum(p['delta'] for p in items))

def check_basis(p,parts,tables):
    """Do not accept gross and external sales on the same side of a test."""
    kinds=set()
    for r in parts:
        key,cell=r['ref'].split(':')
        t=tables[key]
        from ratio50_verify import pos
        y,x=pos(cell)
        headers=norm(' '.join(text for loc,text in t.cells.items()
              if (pos(loc)[0]==y and pos(loc)[1]<x) or
                 (pos(loc)[1]==x and pos(loc)[0]<y and pos(loc)[0]<=3)))
        if re.search('내부거래제거전|총매출|조정전매출',headers):kinds.add('총매출')
        if re.search('외부고객|외부매출|순매출|조정후매출',headers):kinds.add('외부')
    if len(kinds)>1:raise ValueError('상충하는 세부매출 기준')
    if '외부' in kinds and (p['delta'] or p['basis']=='조정 전 · 미배분'):
        raise ValueError('세부 외부매출과 상위 조정 전 금액 혼용')
    if '총매출' in kinds and (p['source_basis'].startswith('외부') or p['external'] is not None):
        raise ValueError('세부 총매출과 상위 외부매출 혼용')
    return next(iter(kinds),'세부 기준 미명시')

def reconcile(plan,groups,reported,targets,has_segment):
    rows=[r for g in groups.values() for r in g]
    parent_refs={c for p in plan['items'] for ref in p['refs'] for c in cells(ref)}
    adj_refs={c for a in plan['unassigned']+plan['already']+[v for p in plan['items'] for v in p['links']] for c in cells(a['ref'])}
    seen=set()
    if {p['id'] for p in plan['items']}!={r['parent'] for r in rows}:raise ValueError('incomplete parents')
    result=[]
    for p in plan['items']:
        rr=[r for r in rows if r['parent']==p['id']]
        split=all(r['split'] for r in rr)
        if any(r['split']!=split for r in rr):raise ValueError('mixed parent and detail')
        for r in rr:
            keys=cells(r['ref'])
            if len(set(keys))!=len(keys) or seen.intersection(keys) or split and (parent_refs|adj_refs).intersection(keys):
                raise ValueError('duplicate or reused source cell')
            seen.update(keys)
        amount=sum(r['v'] for r in rr)
        if not split and (len(rr)!=1 or amount!=p['raw']):raise ValueError('invalid carry')
        attempt=p['id'] in targets
        if not has_segment:status='사업부 표 없음'
        elif split:status=check(amount,p['raw'],5)['status']
        elif attempt:status='분리 미확정'
        elif any(r.get('review') for r in rr):status='대표 분류 검토'
        else:status='세분화 불필요'
        for r in rr:
            r['basis']=p['basis']
            # Do not distribute a segment-only adjustment among multiple products.
            r['adjusted_won']=None if split and p['delta'] else r['v']+(0 if split else p['delta'])
        result.append(dict(p,amount=amount,after=amount+p['delta'],status=status,split=split,
            gap=amount-p['raw'] if split else None,count=len(rr),searched=attempt))
    children=sum(p['after'] for p in result)+plan['orphan']
    independent=[p for p in result if p['split'] and has_segment]
    abs_gap=sum(abs(p['gap']) for p in independent)
    covered=sum(p['raw'] for p in independent)
    max_pct=max((abs(p['gap'])*100/p['raw'] for p in independent),default=None)
    parent_test=check(plan['parent_total'],reported,1)
    final_test=check(children,reported,1)
    absolute=check(abs_gap+covered,covered,1) if covered else None
    status=('검토' if any(v['status']=='검토' for v in [parent_test,final_test]+independent)
            or absolute and absolute['status']=='검토' else
            '비교 불가' if not reported else '금액 일치')
    return dict(plan,items=result,company_parents=parent_test,company_final=final_test,
        raw_child_sum=sum(r['v'] for r in rows),child_total=children,
        independent_count=len(independent),covered=covered,absolute_gap=abs_gap if covered else None,
        absolute_pct=abs_gap*100/covered if covered else None,max_pct=max_pct,
        absolute_status=absolute['status'] if absolute else '비교 불가',status=status)
