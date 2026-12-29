"""Stage 1 only. Detect operating-member hierarchies on arbitrary filing dimensions."""
from report_period import ACTIVE as PERIOD_SPEC
import re
from collections import defaultdict
from stage1_axes import ADJ, CODES, CON, SEG, PROD, SC, parse
from table_search50 import number, flat, SCALES

HEADERS={'영업부문','보고부문','사업부문'}
EXCLUDED=re.compile(r'Geograph|Customer|TimingOfTransfer|PerformanceObligation|Counterpart|Region|Country',re.I)
MEMBER_PATH=re.compile(r'Of(?:Operating|Reportable|Business)Segments?Member')


def matches(rows,amount,precision=0):
    return abs(sum(r['won'] for r in rows)-amount)*2<=precision+sum(r['scale'] for r in rows)


def fact_groups(grid,scope):
    t=grid.t
    if t.unit not in SCALES or scope not in ('연결','별도'):
        return
    target='ConsolidatedMember' if scope=='연결' else 'SeparateMember'
    totals=defaultdict(list)
    groups=defaultdict(list)
    invalid=set()
    for cell,a in t.meta.items():
        ctx=a.get('ACONTEXT','')
        if not ctx.startswith(PERIOD_SPEC.context+'_'):
            continue
        try:
            _,pairs=parse(ctx)
        except ValueError:
            continue
        if [m for _,ax,_,m in pairs if ax==CON]!=[target]:
            continue
        dims=[(ns,ax,m) for ns,ax,_,m in pairs if ax!=CON]
        if len(dims)>1:
            continue
        code=a.get('ACODE','')
        y,x=map(int,re.findall(r'\d+',cell))
        measure=grid.val(grid.at(y,1))
        if code not in CODES and not (code.startswith('entity') and measure in
                  ('수익','매출액','영업수익','총부문수익','부문간수익','외부고객으로부터의수익')):
            continue
        key=(*dims[0][:2],code) if dims else None
        if a.get('ANEGATED')=='Y':
            invalid.add(key)
            continue
        try:
            amount=int(number(t.cells[cell])*SCALES[t.unit])
        except (ArithmeticError,ValueError):
            if grid.val(cell):
                invalid.add(key)
            continue
        paths=[grid.path(grid.at(i,x) for i in range(1,y)),grid.left(y,x)]
        headings=[[grid.val(k) for k in path] for path in paths]
        f=dict(cell=cell,table=t.id,code=code,won=amount,ctx=ctx,raw=t.cells[cell],
               scale=SCALES[t.unit],dims={a:m for _,a,m in dims},measure=measure,
               operating=any(HEADERS.intersection(path) for path in headings),
               subtotal=any('계속영업합계'==v for path in headings for v in path))
        if key:
            groups[key].append(f)
        else:
            totals[code].append(f)
    for (ns,axis,code),rows in groups.items():
        if (ns,axis,code) in invalid or axis in (PROD,SEG) or EXCLUDED.search(axis):
            continue
        if len({r['ctx'] for r in rows})!=len(rows):
            continue
        yield ns,axis,code,rows,totals[code]


def alternate_segments(grid,st):
    """Discover by member and header, never by total alone or by a list of issuers."""
    target=st.get('TQA') or 0
    if target<=0:
        return
    gross={}
    internal={}
    for ns,axis,code,rows,totals in fact_groups(grid,st.get('scope')):
        def member(f):
            return f['dims'][axis]
        def adjustment(f):
            return member(f) in ADJ or member(f).startswith('ReconcilingItemsOfOperatingSegmentsMember')
        subtotals=[r for r in rows if r['subtotal']]
        stopped=[r for r in rows if member(r)=='DiscontinuedOperationsMember']
        adjs=[r for r in rows if adjustment(r)]
        parts=[r for r in rows if r not in subtotals+stopped+adjs]
        if sum(bool(MEMBER_PATH.search(member(r))) and r['won']>0 for r in parts)<2:
            continue
        if not all(r['operating'] and not member(r).startswith(('OperatingSegmentsMember','Total','Subtotal'))
                   for r in parts):
            continue
        if stopped and not subtotals:
            continue
        if subtotals and (len(subtotals)!=1 or not matches(parts+adjs,subtotals[0]['won'],subtotals[0]['scale'])):
            continue
        if (subtotals or code not in CODES) and (len(totals)!=1 or not matches(parts+adjs,totals[0]['won'],totals[0]['scale'])):
            continue
        tid=grid.t.id
        identity='SC' if axis==SC else ns+'_'+axis
        key=f'{SEG}-{identity}-{tid}'
        measures={r['measure'] for r in parts}
        if not adjs and not stopped and not subtotals and len(totals)==1:
            if measures=={'총부문수익'}:
                gross[ns,axis]=parts,totals[0]
                continue
            if measures=={'부문간수익'} and all(f['won']>=0 for f in parts):
                internal[ns,axis]=parts,totals[0]
                continue
        if not matches(parts+adjs,target):
            continue
        if code!='ifrs-full_Revenue':
            key+='-'+parts[0]['cell']
        external='ExternalRevenue' in code and not any(r['won'] for r in adjs)
        yield SEG,key,dict(parts=parts,code=code,exact=True,adjustments=adjs,
            basis='외부 명시' if external else '영업부문 공시',anchors=subtotals+totals,excluded=stopped),False
    for ns,axis in sorted(gross.keys() & internal.keys()):
        parts,top=gross[ns,axis]
        offsets,elim=internal[ns,axis]
        if not (matches(parts,top['won'],top['scale']) and matches(offsets,elim['won'],elim['scale'])):
            continue
        if {r['ctx'] for r in parts}!={r['ctx'] for r in offsets} or elim['won']<=0:
            continue
        if not matches(parts,target+elim['won'],elim['scale']):
            continue
        yield SEG,f'{SEG}-gross-{grid.t.id}-{top["cell"]}',dict(parts=parts,code=top['code'],
            adjustments=[dict(elim,deduct=True)],basis='조정 전 · 미배분',exact=True,anchors=[top]+offsets),False
