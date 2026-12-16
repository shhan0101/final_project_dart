"""Keep the filing's original values separate from portfolio weighting amounts."""
import re
from run import amount, compact

EXTERNAL = re.compile(r'^(?:외부(?:고객|거래처)?(?:으로부터의|과의|에대한|에의|로부터의)?(?:거래)?(?:영업)?(?:매출액?|수익)|외부거래액)$')
INTERNAL = re.compile(r'^(?:부문간|내부|부문간내부)(?:거래)?(?:영업)?(?:매출액?|수익|거래액)$')
GROSS = re.compile(r'^(?:총부문수익|부문수익|총매출액?|매출액?|영업수익|부문매출액?|총수익)$')
VALID = {'XBRL_MATCH','XML_ONLY','SINGLE_SEGMENT'}


def split_table(t, target, companions=None):
    """Only horizontal segment tables with matching totals and current-period cells."""
    def label(key):
        return compact(t.cells.get(key,''))
    def value(key):
        a=t.attrs.get(key,{})
        ctx=a.get('ACONTEXT','')
        if ctx:
            if not ctx.startswith('CFY2026dTQA_') or 'ConsolidatedMember' not in ctx or re.search('Geographical|ProductsAndServices|TimingOfTransfer',ctx):
                raise ValueError('다른 기간 또는 축')
        elif not re.search('당분기|당기누적',compact(t.preceding)) or re.search('전분기|3개월',compact(t.preceding)[-60:]):
            raise ValueError('기간 불명')
        v=amount(t.cells[key])*t.scale
        if v!=int(v):
            raise ValueError('원 단위 미만')
        return int(v)
    if not t.scale:
        return
    rows={}
    for y,row in enumerate(t.grid):
        if not row:continue
        if not re.fullmatch(r'[\d,().△−-]+',label(row[-1])):continue
        if t.attrs.get(row[-1],{}).get('ACONTEXT','').startswith('PFY'):continue
        for name,pattern in [('external',EXTERNAL),('internal',INTERNAL),('gross',GROSS),
                             ('grant',re.compile('^정부보조금으로부터의수익$'))]:
            if pattern.fullmatch(label(row[0])):
                if name in rows:return
                rows[name]=(y,row)
    if 'external' not in rows and not {'gross','internal'} <= rows.keys():return
    key='external' if 'external' in rows else 'gross'
    row=rows[key][1]
    cols=[x for x,k in enumerate(row[:-1]) if k and k!=row[0]]
    if len(cols)<2 or len(set(row[x] for x in cols))!=len(cols):return
    headers=t.grid[:min(y for y,_ in rows.values())]
    if not headers or any(re.search('지역별|제품별|3개월|전분기|전기누적',label(k)) for h in headers for k in h):return
    header=next((h for h in reversed(headers) if len(h)==len(row) and
                 re.search('합계|^계$|총계',label(h[-1])) and
                 all(label(h[x]) and len(label(h[x]))<60 and not re.search('조정|제거|합계|소계|누적|^계$|^국내$|^해외$',label(h[x])) for x in cols)),None)
    if not header or len(set(label(header[x]) for x in cols))!=len(cols):return
    if not ('부문' in t.preceding or any('부문' in label(k) for h in headers for k in h)
            or all('Segment' in t.attrs.get(row[x],{}).get('ACONTEXT','') for x in cols)):return
    values={}
    for kind,(_,r) in rows.items():
        if len(r)!=len(row) or len({r[x] for x in cols})!=len(cols):return
        if any(t.attrs.get(r[x],{}).get('ACONTEXT')!=t.attrs.get(row[x],{}).get('ACONTEXT') for x in cols if label(r[x])):return
        try:
            nums=[None if label(r[x]) in ('','-') else value(r[x]) for x in cols]
            if any(v is None for v in nums) and kind!='grant':
                if kind==key:return
                values[kind]=nums
                continue
            if abs(sum(v for v in nums if v is not None)-value(r[-1]))*2>t.scale:return
            values[kind]=nums
        except ValueError:
            return
    size=len(cols)
    gross=values.get('gross',[None]*size)
    internal=values.get('internal',[None]*size)
    external=values.get('external')
    def refs(x):
        return ','.join(f'{kind}=T{t.number}:{r[x]}' for kind,(_,r) in rows.items())
    if companions is not None and 'gross' in rows and 'internal' in rows:
        for j,x in enumerate(cols):
            companions[t.number,rows['gross'][1][x]]=(gross[j],internal[j],None,refs(x))
    if external is None:
        if 'grant' in rows or any(v is None or v<0 for v in internal):return
        external=[g-i for g,i in zip(gross,internal)]
        if any(v<0 for v in external):return
    if abs(sum(external)+sum(v or 0 for v in values.get('grant',[]))-target)*2>t.scale:return
    chosen=[(t.cells[header[x]],row[x],values[key][j]) for j,x in enumerate(cols)]
    details={row[x]:(gross[j],internal[j],external[j],refs(x))
             for j,x in enumerate(cols)}
    return t,chosen,details,('external' if key=='external' else 'including_intersegment')


def select_split(tables,target,companions=None):
    found=[]
    for t in tables.values():
        if not t.grid:continue
        hit=split_table(t,target,companions)
        if not hit and len(set(map(len,t.grid)))==1 and any(
                EXTERNAL.fullmatch(compact(t.cells.get(k,''))) or INTERNAL.fullmatch(compact(t.cells.get(k,'')))
                for k in t.grid[0][1:]):
            hit=split_table(t.model_copy(update={'grid':[list(r) for r in zip(*t.grid)]}),target,companions)
        if hit:found.append(hit)
    direct=[hit for hit in found if hit[3]=='external']
    best=direct or found
    if len(best)==1:return best[0]


def weights(records, details):
    """One common basis per receipt. Unknown amounts stay unknown in the raw columns."""
    if not records:return []
    bases={r[3] for r in records}
    parts=[]
    for r in records:
        original=r[6]
        parts.append(details.get(r[0],(original if r[3]=='including_intersegment' else None,
                     None,original if r[3]=='external' else None,r[0])))
    complete=all(r[9] in VALID and r[6] is not None for r in records)
    if not complete:
        mode='INCOMPLETE'
    elif bases=={'net_interest'}:
        mode='NET_INTEREST'
    elif all(p[2] is not None for p in parts):
        mode='EXTERNAL' if bases=={'external'} else 'CALCULATED_EXTERNAL'
    elif all(p[0] is not None for p in parts):
        mode='GROSS'
    elif len(bases)==1 and bases<= {'reported','net'}:
        mode='UNKNOWN' if 'reported' in bases else 'NET'
    else:
        mode='INCOMPLETE'
    numerators=[None if mode=='INCOMPLETE' else p[2] if mode in ('EXTERNAL','CALCULATED_EXTERNAL')
                else p[0] if mode=='GROSS' else r[6] for r,p in zip(records,parts)]
    denominator=sum(numerators) if mode!='INCOMPLETE' else None
    return [(r[0],*p,mode,v,denominator,v/denominator if denominator else None)
            for r,p,v in zip(records,parts,numerators)]

