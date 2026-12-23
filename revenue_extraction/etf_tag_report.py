"""Reconcile the frozen ETF DART scan. No API calls."""
from etf_tag_scan import *
from collections import Counter,defaultdict
from axis828_reconcile import build_group, adjustment, OP, value, near, address, checked_bridge, TOTAL

OB='PerformanceObligationsAxis'
def load():
    return [json.loads(l) for l in (OUT/'facts.jsonl').open(encoding='utf8')]

def title(f):
    return flat(f['paths'][0][0][1]) if f['paths'][0] else ''

def ok(f):
    return (f['won'] is not None and f['scale'] and f['dec']==str(1-len(str(f['scale'])))
            and f['neg']!='Y')

def concept(f):
    if f['code'].startswith('entity') and title(f) in ('수익','매출액','영업수익','외부매출액','순매출액','외부고객으로부터의수익') and re.match(r'entity\d+_(Revenue|Sales|OperatingRevenue)',f['code'],re.I):
        return True
    return f['code'] in CODES or re.match(r'entity\d+_(?:ExternalRevenue|NetRevenue|TotalRevenue|RevenueByOperatingSegmentBeforeEliminati|RevenueNotEliminatedIntersegmentAmounts|RevenueFromContractsWithCustomers)Of',f['code'])

def operating_revenue(st):
    # GrossProfit normally means gross profit. Require the complete operating identity.
    if not st or any(f['code']=='ifrs-full_Revenue' for f in st):return
    sales=st[0]
    if sales['code']!='ifrs-full_GrossProfit' or not ok(sales):return
    if not re.fullmatch(r'[ⅠI1]?\.?영업수익(?:\(주[^)]*\))?',title(sales)):return
    if not sales['scope'] or sales['won']<0:return
    rows=[f for f in st if f['table']==sales['table'] and f['ctx']==sales['ctx']
          and f['unit']==sales['unit'] and pos(f['cell'])[1]==pos(sales['cell'])[1]]
    if len(rows)<3 or not sales['ctx'].startswith(PERIOD+'_'):return
    cost=rows[1]
    if not re.fullmatch(r'(?:Ⅱ|II|2)?\.?(?:일반)?영업비용(?:\(주[^)]*\))?',title(cost)):return
    profits=[f for f in rows[2:] if f['code']=='dart_OperatingIncomeLoss']
    if len(profits)!=1 or not ok(cost) or not ok(profits[0]):return
    profit=profits[0]
    if not re.search(r'영업(?:이익|손실|손익)',title(profit)):return
    if sales['won']-abs(cost['won'])!=profit['won']:return
    return dict(sales,operating_check=[{k:f[k] for k in ('table','cell','raw','code','won')}
                                      for f in (cost,profit)])

def company(a):
    for f in a['facts']:
        if not f['unit'] and f['dec']=='-3' and '단위:천,USD' in flat(f['pre']) and re.fullmatch(r'\(?[0-9,]+\)?',f['raw']):
            f.update(unit='천 USD',scale=1000,won=int(f['raw'].strip('()').replace(',',''))*(-1000 if '(' in f['raw'] else 1000))
    st=[f for f in a['facts'] if f['stmt']]
    scope='연결' if any(f['scope']=='연결' for f in st) else '별도' if st else ''
    st=[f for f in st if f['scope']==scope]
    refs=[f for f in st if f['code']=='ifrs-full_Revenue' and ok(f)]
    if not refs and st and title(st[0]).startswith('영업수익') and ok(st[0]) and st[0]['code'].startswith('entity'):
        refs=[st[0]]
    ref=refs[0] if len(refs)==1 else None
    if not refs:ref=operating_revenue(st)
    fs=[f for f in a['facts'] if f['scope']==scope and not f['stmt']]
    if ref:
        fs=[f for f in fs if not f['unit'] or currency_of(f['unit'])==currency_of(ref['unit'])]
    return scope,ref,fs

def item_table(f):
    if ('보고부문' in f['head'] or '영업부문' in f['head'] or '영업부문에 대한 공시' in f['pre']
            or 'ProductsAndServicesAxis' in f['ctx']):return False
    return bool(re.search('품목별|제품별|제품군별|제품과용역에대한공시|AnalysisOfRevenueFromContractsWithCustomersByItem',flat(f['pre'][-95:])+f['ctx']))

def special(f):
    return bool(re.match('Adjustment|ConsolidationAdjustment|EliminationOfIntersegment|DiscontinuedOperationsReconciling',f['dims'].get(SEG,''),re.I))

def refine(g,fs,ref,*,defer_discontinued=False):
    ps,ad=g['parts'],g['adjustments']
    for f in ps[:]:
        if special(f):
            ad.append(f)
            ps.remove(f)
    if not ref or not ps or near(ps+ad,ref):return
    first=ps[0]
    local=[f for f in fs if f['table']==first['table'] and ok(f)]
    stopped=[f for f in ps if f['dims'][SEG]=='DiscontinuedOperationsMember']
    if not defer_discontinued and stopped and near([f for f in ps+ad if f not in stopped],ref):
        g['excluded'].extend(stopped)
        g['parts']=[f for f in ps if f not in stopped]
        g['notes'].append('계속영업 기준으로 중단영업 제외')
        return
    recon=[f for f in local if f['code']==first['code'] and set(f['dims'])=={SC}
           and f['dims'][SC].startswith('DiscontinuedOperationsReconciling')]
    if not defer_discontinued and recon and near(ps+ad+recon,ref):
        ad.extend(recon)
        g['notes'].append('중단영업 조정 반영')
        return
    for i,f in enumerate(ps):
        if i and f['dims'][SEG].lower().startswith('subtotal') and near(ps[:i],f) and near(ps[:i]+ps[i+1:]+ad,ref):
            g['excluded'].append(ps.pop(i))
            g['notes'].append('하위부문과 중복된 소계 제외')
            return
    if first['code']!='ifrs-full_RevenueFromContractsWithCustomers':return
    extra=[f for f in local if f['dims'] and f['won'] and
           (f['code']=='ifrs-full_RevenueFromGovernmentGrants' or
            title(f)=='임대수익' or ('지분법손익' in title(f) and 'ProfitLossOfAssociates' in f['code']))]
    keys={f['dims'][SEG] for f in ps}
    if extra and all(len(f['dims'])==1 and next(iter(f['dims'].values())) in keys for f in extra) and near(ps+ad+extra,ref):
        g['extra']=extra
        g['notes'].append('계약수익 외 '+', '.join(title(f) for f in extra)+' 포함')

def split(fs,ref,*,defer_discontinued=False):
    groups=defaultdict(list)
    for f in fs:
        if concept(f) and set(f['dims']) in ({SEG},{SC},{SEG,SC}):
            groups[f['table'],f['code']].append(f)
    candidates=[]
    for (tid,code),rows in groups.items():
        if any(item_table(f) for f in rows):continue
        alt=not any(SEG in f['dims'] for f in rows)
        if alt:
            if not any(re.search('Of(?:(?:Operating|Reportable|Business)?Segments?|EntitysTotalForSegmentConsolidationItems)Member',f['dims'][SC]) and f['dims'][SC]!=OP for f in rows):continue
            rows=[dict(f,dims={SEG:f['dims'][SC]}) for f in rows]
        parts=[f for f in rows if SEG in f['dims'] and not adjustment(f['dims'].get(SC,''))]
        if not parts:continue
        gross=any(SC in f['dims'] for f in parts)
        net=[f for f in parts if SC not in f['dims']]
        if gross and net:
            parts=[f for f in parts if SC in f['dims']]
        reason=''
        try:
            if not all(ok(f) for f in rows):raise ValueError('단위·부호·빈칸 확인')
            if sum(f['won']>0 for f in parts)<2:
                ad=[f for f in rows if adjustment(f['dims'].get(SC,'')) or adjustment(f['dims'].get(SEG,''))]
                ps=[f for f in parts if f not in ad]
                if not ps or len({f['dims'][SEG] for f in ps})!=len(ps) or len(ad)>1:
                    raise ValueError('부문 또는 조정 중복')
                g=dict(parts=ps,adjustments=ad,notes=['양수 부문 1개 이하'],anchors=[],excluded=[])
            else:
                g=build_group((tid,code,gross),parts,rows)
            if gross and net:
                g['excluded'].extend(net)
                g['notes'].append('조정 후 열 중복 제외')
            if not g['adjustments']:
                bridge,anchor=checked_bridge(g['parts'],[f for f in fs if ok(f)],code,parts[0]['scale'])
                if anchor:g.update(adjustments=bridge,anchors=[anchor],notes=g['notes']+['별도 조정표'])
            refine(g,fs,ref,defer_discontinued=defer_discontinued)
        except ValueError as e:
            reason=str(e)
            g=dict(parts=parts,adjustments=[],notes=[],anchors=[],excluded=[])
        ps,ad=g['parts'],g['adjustments']
        valid=not reason
        used=ps+ad+g.get('extra',[])
        gap=value(used)-ref['won'] if ref and valid else None
        passed=bool(ref and valid and near(used,ref))
        candidates.append(dict(extra=g.get('extra',[]),**{k:g[k] for k in ('parts','adjustments','notes','anchors','excluded')},
            table=tid,code=code,gap=gap,passed=passed,reason=reason,alt=alt))
    candidates.sort(key=lambda g:(not g['passed'],bool(g['reason']),g['code']!='ifrs-full_Revenue',len(g['adjustments'])>0))
    return candidates

if __name__=='__main__':
    counts=Counter()
    for a in load():
        scope,ref,fs=company(a)
        gs=split(fs,ref)
        counts['total' if ref else 'missing']+=1
        if not gs:continue
        g=gs[0]
        counts[g['reason'] or ('pass' if g['passed'] else 'gap')]+=1
        if not g['passed']:
            print(a['name'],g['table'],g['code'].split('_')[1][:15],len(g['parts']),g['reason'] or round(g['gap']/1e8,3) if ref else '-',g['parts'][0]['pre'][-37:])
    print(counts)
