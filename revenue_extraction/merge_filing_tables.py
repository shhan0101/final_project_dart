"""Deduplicate validated interpretations within a single DART filing."""
import re
from table_search50 import flat,SCALES

def label(name):
    name=re.sub(r'\((?:주\d+|\*+\d*)\)$','',flat(name))
    return re.sub(r'(?<=.)(?:사업부문|사업부|부문)$','',name).casefold()

def aliases(xml,groups):
    names={label(x['name']) for g in groups for x in g['rows']}
    result={}
    # Only expand acronyms explicitly defined in this filing.
    for short in names:
        if not re.fullmatch('[a-z]{2,8}',short):
            continue
        pattern=r'(?<![A-Za-z])'+short.upper()+r'\s*\(([A-Za-z &-]{4,100})\)'
        full={label(m) for m in re.findall(pattern,xml) if label(m) in names}
        if len(full)==1:
            result[short]=full.pop()
    return result

def breakdown(g,alias):
    parts=[]
    for x in g['rows']:
        name=label(x['name'])
        name=alias.get(name,name)
        adj=x['adj']
        if re.fullmatch('기타(?:부문)?(?:및)?내부거래(?:제거|조정)?',name):
            name='기타'
            adj=True
        if name=='기타' and '기타부문및내부거래' in flat(g.get('context','')):
            adj=True
        parts.append((name,adj,x['won']))
    return sorted(parts)

def equivalent(a,b,left,right):
    if a.get('basis','')!=b.get('basis','') or len(left)!=len(right):
        return False
    if a.get('axis') and b.get('axis') and (a['axis']!=b['axis'] or a.get('fixed')!=b.get('fixed')):
        return False
    sa,sb=SCALES[a['unit']],SCALES[b['unit']]
    def close(x,y):
        return x==y if sa==sb else 2*abs(x-y)<=sa+sb
    if not close(sum(t[2] for t in left),sum(t[2] for t in right)):
        return False
    # Match names first. For an abbreviated subsidiary, require at least two
    # other corroborating rows and an unambiguous corporate suffix.
    def company(short,long):
        stem,mark,_=long.partition('㈜')
        return bool(mark and len(short)>=3 and stem.endswith(short))
    remaining=list(right)
    unmatched=[]
    for name,adj,value in left:
        hit=next((t for t in remaining if t[:2]==(name,adj) and close(value,t[2])),None)
        if hit is None:
            unmatched.append((name,adj,value))
        else:
            remaining.remove(hit)
    if not unmatched:
        return True
    if len(unmatched)!=1 or len(left)<3:
        return False
    x,y=unmatched[0],remaining[0]
    return (not x[1] and not y[1] and close(x[2],y[2])
            and (company(x[0],y[0]) or company(y[0],x[0])))

def representatives(groups,xml,merged):
    alias=aliases(xml,groups)
    rows=[breakdown(g,alias) for g in groups]
    kept=[]
    removed={}
    # Compare to the finest retained original, never via a rounded intermediary.
    for i in sorted(range(len(groups)),key=lambda i:SCALES[groups[i]['unit']]):
        match=next((j for j in kept if equivalent(groups[i],groups[j],rows[i],rows[j])),None)
        if match is None:
            kept.append(i)
        else:
            removed[i]=match
    kept.sort()
    numbers={j:n for n,j in enumerate(kept,1)}
    def ref(g):
        return dict(table=g['table'],unit=g['unit'],method=g['method'],
                    cells=[[x['cell'],x.get('label','')] for x in g['rows']])
    for i,j in removed.items():
        merged.append(dict(dropped=ref(groups[i]),kept=ref(groups[j]),number=numbers[j]))
    return [groups[i] for i in kept]
