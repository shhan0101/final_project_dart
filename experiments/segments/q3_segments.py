"""2026 Q3 only. Recover aligned business members even without a total in the note."""
import re
from run import amount, compact

PREFIX = 'CFY2026dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember'
MEMBER = re.compile(r'(?:SegmentConsolidationItemsAxis|SegmentsAxis)_(?:entity\d+_|ifrs-full_AllOtherSegmentsMember$)')
SKIP = re.compile(r'합계|소계|제거|조정|거래|^계$|^(?:영업|보고)?부문$|매출|수익|^3개월$|^누적$|^[\d,(). -]+$')


def candidate(t, target):
    members = {}
    for k, a in t.attrs.items():
        ctx = a.get('ACONTEXT', '')
        if not ctx.startswith(PREFIX) or a.get('ACODE') != 'ifrs-full_Revenue':
            continue
        if not MEMBER.search(ctx):
            continue
        if (re.search('Geographical|ProductsAndServices|Elimination|Reconciling|TimingOfTransfer', ctx)
                or ctx in members or a.get('ANEGATED') != 'N'
                or a.get('ADECIMAL') != str(1-len(str(t.scale)))):
            return
        members[ctx] = k
    if len(members) < 2:
        return
    values=set(members.values())
    positions=[(i,j,k) for i,row in enumerate(t.grid) for j,k in enumerate(row) if k in values]
    if len(positions)!=len(values):
        return
    horiz=len({i for i,_,_ in positions})==1
    if not horiz and len({j for _,j,_ in positions})!=1:
        return
    grid=t.grid if horiz else list(zip(*t.grid))
    y=positions[0][0 if horiz else 1]
    cols=[j if horiz else i for i,j,_ in positions]
    if y>=len(grid) or min(cols)==0:
        return
    label=''.join(compact(t.cells.get(k,'')) for k in grid[y][:min(cols)])
    if not re.search('매출|수익',label) or re.search('내부|부문간|이자|총부문',label):
        return
    for head in reversed(grid[:y]):
        if len(head)<=max(cols):
            continue
        names=[t.cells.get(head[x],'') for x in cols]
        if all(1<=len(n)<=40 and not SKIP.search(compact(n)) for n in names) and len(set(map(compact,names)))==len(cols):
            break
    else:
        return
    try:
        chosen=[(name,k,amount(t.cells[k])*t.scale) for name,(_,_,k) in zip(names,positions)]
    except ValueError:
        return
    if not t.scale or abs(sum(v for _,_,v in chosen)-target)*2>t.scale:
        return
    title=re.split(r'[>。]',compact(t.preceding))[-1][-45:]
    basis='external' if re.search('외부.{0,12}(매출|수익)',label+' '+title) else 'net' if '순매출' in label else 'reported'
    return t,chosen,{},basis


def aligned_segments(tables,target):
    hits=[hit for t in tables.values() if (hit:=candidate(t,target))]
    by_values={}
    for hit in hits:
        signature=tuple(sorted((compact(n),v) for n,_,v in hit[1]))
        if signature not in by_values or hit[3]=='external':
            by_values[signature]=hit
    if len(by_values)==1:
        return next(iter(by_values.values()))
