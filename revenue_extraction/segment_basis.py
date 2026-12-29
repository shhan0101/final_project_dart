"""Deterministic pre-detail node. Only promote reconciled DART segment matrices."""
from report_period import ACTIVE as PERIOD_SPEC
import re
from all_table_candidates import SCALES,flat
from verify_selected import pos
from detail_limits import rounding_limit,source_scale

TERMS = re.compile('외부고객|외부매출|순매출|내부거래|내부매출|부문간매출|부문간거래|Intersegment|ExternalCustomers',re.I)
METRIC = {
    'internal':r'(?:부문간)?(?:내부매출|내부거래|부문간매출)(?:액)?',
    'external':r'(?:순매출|외부매출|외부고객(?:으로부터의|과의)?(?:매출|수익))(?:액)?',
    'gross':r'총매출(?:액)?',
}

def norm(v):
    return re.sub(r'(사업부문|부문|사업부)$','',re.sub(r'[^가-힣a-z0-9]','',v.lower().replace('및','')))

def matrix(t,parents,total,precision=1):
    # Accept only direct, aligned rows/columns. Never allocate a consolidated adjustment.
    if not t.grid:
        return
    cells=t.cells
    labels={}
    for p in parents:
        name=norm(p['name'])
        found=[pos(k) for k,v in cells.items() if name and
               (norm(v)==name or (len(name)>=3 and norm(v).endswith(name)))]
        if len(found)!=1:
            return
        labels[p['value']]=found[0]
    if len(set(labels.values()))!=len(parents):
        return
    unit=SCALES[t.unit]
    out={}
    for role,pattern in METRIC.items():
        headers=[pos(k) for k,v in cells.items() if re.fullmatch(pattern,flat(v))]
        if len(headers)!=1:
            continue
        y,x=headers[0]
        col_labels=all(a<y and b>x for a,b in labels.values())
        row_labels=all(a>y and b<x for a,b in labels.values())
        if not (col_labels or row_labels):
            continue
        block={}
        for ref,(a,b) in labels.items():
            key=f'R{y}C{b}' if col_labels else f'R{a}C{x}'
            v=flat(cells.get(key,'')).replace(',','')
            if not re.fullmatch(r'-?\d+|\(\d+\)',v):
                break
            ctx=t.meta[key].get('ACONTEXT','')
            if ctx and not ctx.startswith(PERIOD_SPEC.context):
                break
            n=int(v.strip('()'))*unit*(-1 if v.startswith('(') else 1)
            block[ref]=dict(krw=n,cell=key,table=t.id)
        if len(block)==len(parents):
            out[role]=block
    if 'external' not in out:
        return
    if abs(sum(v['krw'] for v in out['external'].values())-total)>rounding_limit(precision,(unit for _ in parents)):
        return
    for p in parents:
        ref=p['value']
        g=out.get('gross',{}).get(ref,{}).get('krw',p['krw'])
        n=out['external'][ref]['krw']
        parent_scale=source_scale(p)
        if n<0 or abs(g-p['krw'])>rounding_limit(parent_scale,[unit]):
            return
        gross_scale=unit if 'gross' in out else parent_scale
        if 'internal' in out and abs(g-abs(out['internal'][ref]['krw'])-n)>rounding_limit(gross_scale,[unit,unit]):
            return
    return out

def basis_search(parts,tables,total,precision=1):
    parents=[p for p in parts if not p['adjustment']]
    evidence={}
    valid=[]
    for t in tables.values():
        if not (TERMS.search(flat(t.text)) or TERMS.search(t.raw)):
            continue
        text=flat(t.text)
        names=[p['name'] for p in parents if norm(p['name']) and norm(p['name']) in norm(text)]
        if not t.unit:
            status='note_or_no_unit'
        elif t.ctx and not any(c.startswith(PERIOD_SPEC.context) for c in t.ctx):
            status='other_period'
        elif '지역' in text[:120] and not names:
            status='geography'
        elif len(names)!=len(parents) or not parents:
            status='not_all_segments'
        elif ('재무제표' in t.section and ('연결' in t.section)!=(t.scope=='연결')):
            status='scope'
        elif not t.ctx and not re.search(PERIOD_SPEC.header,text[:150]+flat(t.pre[-90:])):
            status='period_unverified'
        else:
            data=matrix(t,parents,total,precision)
            status='matched' if data else 'no_verified_split'
            if data:
                valid.append(data)
        evidence[t.id]=status
    state=dict(scanned=len(tables),evidence=evidence,segments={},status='unresolved')
    if valid:
        valid.sort(key=lambda v:'internal' not in v)
        conflict=any(len({abs(v[role][p['value']]['krw']) for v in valid if role in v})>1
                     for role in ('internal','external') for p in parents)
        state['status']='conflict' if conflict else ('verified' if 'internal' in valid[0] else 'external_only')
    for p in parents:
        key=p['value']
        info=dict(name=p['name'],source=dict(krw=p['krw'],table=p['table'],cell=key),
                  internal=None,external=None)
        if state['status'] in ('verified','external_only'):
            for role in ('internal','external'):
                if role in valid[0]:
                    info[role]=valid[0][role][key]
        state['segments'][key]=info
    return state
