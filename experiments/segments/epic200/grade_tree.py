"""Use the fixed 50-company reference only after freezing model decisions."""
from tree50 import OUT,D,Counter,Tree,c,load,sha,relation,estimate,verdict,json
from semantic_check import tables
from reconcile import read,ROOT
from collections import defaultdict
import re

def close(a,b):return verdict(a,b) in ('EXACT','NEAR')
def plain(s):
    return re.sub(r'^\s*[-•·]\s+','',s)

def match(label,x):
    if not label.strip(): return ''
    return next((s for s in x.get('labels',{}).values() if c.compact(plain(s))==c.compact(plain(label))),'')

def result(r,raw,p,ref):
    vals=p['values']
    tree=Tree.model_validate_json(raw['text']) if raw['status']=='completed' else Tree(basis='UNKNOWN',roots=[],adjustment_ids=[])
    ids=[n.amount_id for n in tree.roots]+tree.adjustment_ids
    valid=bool(tree.roots) and tree.basis!='UNKNOWN' and all(i in vals for i in ids) and len(ids)==len(set(ids))
    net=sum(vals[i]['krw'] for i in ids) if valid else None
    same_table=valid and len({vals[i]['id'].split(':')[0] for i in ids})==1
    balanced=close(net,r['total'])
    used=set(ids)
    cand=[]
    for n in tree.roots:
        x=vals.get(n.amount_id,{})
        source=match(n.name,x)
        kids=[]
        for child in n.children:
            v=vals.get(child.amount_id,{})
            label=match(child.name,v)
            present=bool(child.name.strip()) and child.name in p['text']
            accepted=bool(label and child.amount_id not in used and v['rows']==1)
            if accepted: used.add(child.amount_id)
            if not present and not label: continue
            kids.append(dict(name=label or child.name,cell=v['id'] if accepted else None,
                         krw=v['krw'] if accepted else None,products=[z for z in child.children if z.strip() and z in p['text']]))
        choices=[(b,amt,rel) for b,amt in ref if source and (rel:=relation(plain(source),b,p['text']))]
        cand.append(dict(ai=n.name,name=source,cell=x.get('id'),krw=x.get('krw'),children=kids,options=choices))
    paired=set()
    for z in cand:
        if len(z['options'])!=1:continue
        b,amt,how=z['options'][0]
        if sum(any(y[0]==b for y in zz['options']) for zz in cand)!=1: continue
        paired.add(b)
        z.update(epic=b,reference=amt,method=how,check=verdict(amt,z['krw']))
    labels=valid and all(z['name'] for z in cand)
    amounts=valid and len(cand)==len(ref) and all(close(b,a) for a,b in zip(sorted(z['krw'] for z in cand),sorted(z[1] for z in ref)))
    passed=labels and len(paired)==len(ref)==len(cand) and all(z.get('check') in ('EXACT','NEAR') for z in cand)
    status=('응답 중단' if raw['status']!='completed' else '보류' if not tree.roots else 'ID 오류' if not valid else
            '명칭 확인 필요' if not labels else '전 행 근접' if passed else
            '금액 초과 포함' if any(z.get('check')=='DIFFERENT' for z in cand) else '분류·명칭 미대응')
    return dict(name=r['name'],code=r['code'],receipt=r['receipt'],target=r['total'],net=net,balanced=balanced,valid=valid,labels=labels,
                single=same_table,passed=passed,amounts=amounts,roots=cand,status=status,basis=tree.basis,
                adjustment=[vals.get(k,{}).get('id') for k in tree.adjustment_ids],unpaired=[x for x in ref if x[0] not in paired])

def main():
    m=load(OUT/'sample.json')
    old=load(D/'checks.json')
    prev=load(D/'semantic_v2.json')
    reports={r['receipt']:r for r in read(ROOT/'results/2026Q3/reports.csv')}
    data=[];cost=0;usage=Counter()
    for r,x,s in zip(m,old,prev,strict=True):
        code=r['code']
        assert code==x['code'] and x['name']==s['name']
        raw=load(OUT/(code+'.response.json'))
        path=OUT/(code+'.input.json')
        assert r['digest']==sha(path.read_bytes())==raw['digest']
        p=load(path)
        cost+=estimate(raw['usage'])
        for field in ['input_tokens','output_tokens']: usage[field]+=raw['usage'][field]
        ref=[(z[3],z[4]) for z in x['pairs'] if z[3]]
        y=result(r,raw,p,ref)
        y['old_semantic']=s['passed']
        # Reopen XML and verify selected numerical evidence against physical cells.
        from tree50 import num
        ids={z['cell'] for z in y['roots']}|set(y['adjustment'])|{kid['cell'] for z in y['roots'] for kid in z['children']}
        ids.discard(None)
        values={v['id']:v['krw'] for v in p['values'].values() if v['id'] in ids}
        for t in tables(reports[r['receipt']],{int(i[1:].split(':')[0]) for i in ids}):
            for k,txt in t.cells.items():
                ident=f'T{t.number}:{k}'
                if ident in values:
                    assert int(num(txt)*t.scale)==values.pop(ident)
        assert not values
        data.append(y)
    assert len(data)==50
    (OUT/'trees.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(Counter(y['status'] for y in data),cost,usage)
    print({k:sum(bool(y[k]) for y in data) for k in ('valid','labels','balanced','single','passed','amounts')})
    print('both',[(y['name'],y['balanced']) for y in data if y['passed']])
    print('bad',[(y['name'],[z['ai'] for z in y['roots'] if not z['name']]) for y in data if not y['labels']])
    print('child',sum(any(z['children'] for z in y['roots']) for y in data),sum(any(k['krw'] is not None for z in y['roots'] for k in z['children']) for y in data),sum(any(k['products'] for z in y['roots'] for k in z['children']) for y in data))
    return data,cost,usage
if __name__=='__main__': main()
