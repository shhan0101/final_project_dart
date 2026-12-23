"""DART axis tags and reconciliation checks used by the ETF pipeline."""
import hashlib, re
from collections import defaultdict

SEG='SegmentsAxis'
PROD='ProductsAndServicesAxis'
SC='SegmentConsolidationItemsAxis'
CON='ConsolidatedAndSeparateFinancialStatementsAxis'
AXES={SEG:'사업부',PROD:'제품'}
SCALE={'원':1,'천원':1000,'백만원':10**6,'억원':10**8}
CODES={'ifrs-full_Revenue','ifrs-full_RevenueFromContractsWithCustomers'}
ADJ={'MaterialReconcilingItemsMember','EliminationOfIntersegmentAmountsMember','UnallocatedAmountsMember'}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def tags(d):
    st=d.get('st',{})
    scope='ConsolidatedMember' if st.get('scope')=='연결' else 'SeparateMember'
    facts=[]
    for table,cell,unit,dec,neg,code,ctx,value in d['facts']:
        if code not in CODES:continue
        if not ctx.startswith('CFY2026dTQA_ifrs-full_'+CON+'_ifrs-full_'+scope+'_'):continue
        pairs=re.findall(r'_(?:ifrs-full|dart|entity\d+)_([A-Za-z0-9]+Axis)_(?:ifrs-full|dart|entity\d+)_([^_]+)',ctx)
        dims={a:b for a,b in pairs if a!=CON}
        if not set(dims)&{SEG,PROD,SC}:continue
        if unit not in SCALE or not re.fullmatch(r'-?[0-9,]+|\([0-9,]+\)',value):continue
        num=int(value.replace(',','').replace('(','-').replace(')',''))*SCALE[unit]
        facts.append(dict(table=table,cell=cell,scale=SCALE[unit],code=code,ctx=ctx,dims=dims,won=num))
    return facts

def audit(d,axis,fs):
    target=d.get('st',{}).get('TQA')
    hits=[f for f in fs if axis in f['dims'] and f['won']>0 and f['dims'].get(SC) not in ADJ]
    groups=defaultdict(list)
    for f in fs:
        dims=f['dims']
        if not set(dims)<={axis,SC}:continue
        if axis not in dims:continue
        if dims.get(SC) in ADJ:continue
        groups[f['table'],f['code'],SC in dims].append(f)
    checks=[]
    if target and target>0:
        for (table,code,has_sc),rows in groups.items():
            if sum(r['won']>0 for r in rows)<2:continue
            if has_sc and any(r['dims'][SC]!='OperatingSegmentsMember' for r in rows):continue
            if len({r['dims'][axis] for r in rows})!=len(rows):continue
            adjustments=[f for f in fs if has_sc and f['table']==table and f['code']==code
                and set(f['dims'])=={SC} and f['dims'][SC] in ADJ]
            if len({r['ctx'] for r in adjustments})!=len(adjustments):continue
            used=rows+adjustments
            if len({r['scale'] for r in used})>1:continue
            total=sum(f['won'] for f in used)
            diff=total-target
            checks.append(dict(table=table,code=code,total=total,diff=diff,
                exact=abs(diff)*2<=sum(f['scale'] for f in used),ok=abs(diff)*100<target,
                cells=[(f['cell'],f['won']) for f in used]))
    if not hits:status='미검출'
    elif not target or target<=0:status='전사액 미확보'
    elif not checks:status='검산 묶음 없음'
    elif any(g['ok'] for g in checks):status='통과'
    else:status='검토'
    return dict(status=status,hits=len(hits),checks=checks,exact=any(g['exact'] for g in checks),
        mixed=any(g['ok'] for g in checks) and any(not g['ok'] for g in checks),
        refs=[f["table"]+':'+f["cell"] for f in hits])
