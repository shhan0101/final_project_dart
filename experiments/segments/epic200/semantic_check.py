"""Offline post-hoc comparison. Do not feed aliases or reference amounts to extraction."""
import json
import re
from bisect import bisect_right
from blind50 import D, ROOT, c, load, read, sha, verdict
from reconcile import key, similarity

def tables(r, selected=None):
    n=r['receipt']
    b=(ROOT.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_bytes()
    if sha(b)!=r['sha256']: raise ValueError(n)
    xml=b.decode('utf-8-sig')
    starts=[m.start() for m in re.finditer('<TABLE ',xml)]
    for m in re.finditer(r'<TABLE .*?</TABLE>',xml,re.S):
        if selected is None and 'ifrs-full_Revenue' not in m[0]: continue
        i=bisect_right(starts,m.start())
        if selected is None or i in selected:
            yield c.table(i,m[0],xml[m.start()-1200:m.start()])

def headers(t,k):
    for y,row in enumerate(t.grid):
        if k in row:
            j=row.index(k)
            return list(dict.fromkeys(a[j] for a in t.grid[:y] if j<len(a)))+row[:j]
    return []

def candidates(t):
    for k,a in t.attrs.items():
        ctx=a.get('ACONTEXT','')
        if not (ctx.startswith('CFY2026dTQA_') and 'ConsolidatedMember' in ctx and
                a.get('ACODE')=='ifrs-full_Revenue' and t.scale): continue
        axis='제품' if 'ProductsAndServicesAxis' in ctx else '부문' if 'SegmentsAxis' in ctx else ''
        if not axis: continue
        labels=[h for h in headers(t,k) if t.cells[h] and not re.search(
            r'합계|조정|누적|3개월|보고부문|^부문$|^영업부문$|^제품과 용역$|매출액|^수익$|^[\d,(). -]+$',t.cells[h])]
        if len(labels)!=1: continue
        h=labels[0]
        yield dict(axis=axis,source=t.cells[h],label_cell=f'T{t.number}:{h}',id=f'T{t.number}:{k}',
                   krw=int(c.amount(t.cells[k])*t.scale))

def relation(a,b,text):
    if similarity(a,b): return '표기'
    if {key(a),key(b)} in ({'차량','자동차'},{'nandflash','nand'},{'수퍼마켓','슈퍼'}):
        return '동의어 후보'
    norm=lambda x:' '.join(x.replace('엘지','LG').split())
    if '약칭' in c.compact(text) and re.search(re.escape(norm(a))+r'\s+'+re.escape(b)+r'(?=\s|$)',norm(text)):
        return '공시 약칭 후보'
    return ''

def evaluate(r,x):
    p=load(D/(r['code']+'.input.json'))
    source=[z for z in x['pairs'] if z[0]]
    target=[z[3:5] for z in x['pairs'] if z[3]]
    ids=[k for z in source for k in z[1]]
    ts={t.number:t for t in tables(r,{int(k[1:].split(':')[0]) for k in ids})}
    rows=[]
    for name,ks,v,*_ in source:
        origins=[]
        for k in ks:
            i,cell=k.split(':')
            t=ts[int(i[1:])]
            found=[h for h in headers(t,cell) if t.cells[h].strip() and key(t.cells[h])==key(name) and key(name)]
            found=[h for h in found if t.cells[h]==name] or found
            if len(found)==1: origins.append((t.cells[found[0]],i+':'+found[0]))
        raw=origins[0][0] if origins and len(origins)==len(ks) and len({a for a,_ in origins})==1 else ''
        options=[(b,amt,rel) for b,amt in target if raw and (rel:=relation(raw,b,p['text']))]
        rows.append(dict(source=raw,headers=origins,ai=name,krw=v,options=options))
    used=set()
    for z in rows:
        if len(z['options'])!=1: continue
        b,amt,rel=z['options'][0]
        if sum(any(y[0]==b for y in w['options']) for w in rows)!=1: continue
        z.update(reference=b,method=rel,check=verdict(amt,z['krw']))
        if z['check'] in ('EXACT','NEAR'): used.add(b)
    ok=bool(rows) and len(used)==len(rows)==len(target) and x['net'] is not None
    return dict(name=x['name'],rows=rows,passed=ok,balanced=x['balanced'])

if __name__=='__main__':
    data=[evaluate(r,x) for r,x in zip(load(D/'sample.json'),load(D/'checks.json'),strict=True) if r['code']==x['code']]
    assert len(data)==50
    print([(x['name'],x['balanced']) for x in data if x['passed']])
    print(sum(bool(z['source']) for x in data for z in x['rows']),sum(len(x['rows']) for x in data))
    (D/'semantic_v2.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    r=next(r for r in read(ROOT/'results/2026Q3/reports.csv') if r['code']=='005930')
    out=[v for t in tables(r) for v in candidates(t)]
    print([(x['id'],x['source']) for x in out][:22])
    (D/'samsung_candidates.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8')
