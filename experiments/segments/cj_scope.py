"""CJ pilot: same ledger for staged and full-document runs. Values in KRW millions."""
import re
from collections import defaultdict
SCOPE={'T20':'CJ프레시웨이','T26':'CJ푸드빌','T32':'CJ올리브영','T34':'CJ ENM',
       'T41':'CJ CGV','T47':'스튜디오드래곤','T199':'CJ제일제당','T213':'CJ대한통운'}
# Reviewed subtable ownership for independently disclosed residual lines.
OWNER={'T20':0,'T26':0,'T32':2,'T41':3,'T47':3}
def other(label):
    return re.sub(r'\s','',label).startswith('기타')

def check_basis(group,key,target,missing,blocked):
    by_scope=defaultdict(int)
    for r in group:
        if r[key] is not None:by_scope[r['scope']]+=r[key]
    n=sum(r[key] is not None for r in group)
    same=[r[key] for r in group if r['scope']=='CJ그룹' and r[key] is not None]
    reasons=[]
    if any(r['scope']!='CJ그룹' for r in group):reasons.append('연결 범위 차이')
    if n!=len(group) or not n:reasons.append('기준 금액 부족')
    if missing:reasons.append('미대응 태그')
    if blocked:reasons.append('귀속 미확정')
    delta=None if reasons else sum(same)-target
    match=delta is not None and abs(delta)*2<=n+1 and abs(delta)*1000<=abs(target)
    if delta is not None and not match:reasons.append('금액 불일치')
    return dict(n=n,scope_totals=dict(by_scope),target=target,subtotal=sum(same) if same else None,
                delta=delta,unresolved=target-sum(same) if not match else 0,
                status=' · '.join(reasons) or '일치',match=match)

def reconcile(children,facts,picks,parents):
    active={i:v for i,v in parents.items() if '기타' not in v[0]}
    rec={};errors=[]
    for x in picks:
        if x.ref not in facts or any(i not in range(len(children)) for i in x.ids):
            errors.append('근거 오류 '+x.ref);continue
        r=rec.setdefault(x.ref,dict(**facts[x.ref],ref=x.ref,ids=[],why=x.why,mode=x.mode))
        r['ids']=sorted(set(r['ids']).union(x.ids))
        if x.mode=='hold':r['mode']='hold'
    for k,r in list(rec.items()):
        ps=sorted({children[i].p for i in r['ids']})
        if not ps or not set(ps)<=set(active):
            del rec[k];errors.append('상위 기타 또는 범위 밖 '+k);continue
        r['p']=ps
        if len(ps)>1:r['mode']='mixed'
        elif r['mode']=='mixed' and len(r['ids'])>1:r['mode']='use'
        if '건설' in r['label'] and 2 in ps:
            r.update(mode='hold',why='T8 건설 귀속 충돌')
    # Add only independent detail cells. A secondary schedule cannot add a duplicate residual.
    for k,f in facts.items():
        tid=f['table']
        if tid not in OWNER or not other(f['label']):continue
        p=OWNER[tid]
        if p not in active:continue
        sibling=any(r['table']==tid and not other(r['label']) and r['mode']=='use'
                    and r['p']==[p] for r in rec.values())
        if not sibling:
            if k in rec:rec[k]['mode']='hold'
            continue
        rec[k]=dict(**f,ref=k,p=[p],ids=[],mode='use',why='하위 기타 · 원문 행 1회 포함',auto=k not in rec)
    drama=any(r['table']=='T34' and '영화드라마' in r['label'] and r['mode']=='use' for r in rec.values())
    seen={};covered=set()
    for r in rec.values():
        r['scope']=SCOPE[r['table']]
        r['tags']=['기타'] if other(r['label']) else list(dict.fromkeys(children[i].name for i in r['ids']))
        if drama and r['table']=='T47':r.update(mode='hold',why='영화드라마 연결 중복 위험')
        # CJ pilot post-audit, never remap a mismatched tag by guessing an index.
        content=' '.join(r['tags'])
        if r['mode']=='use' and not other(r['label']):
            patterns={'건강 및 미용':'건강|미용|뷰티|웰니스','입장료':'입장료|영화관람|티켓',
                      '컨세션':'매점|컨세션','광고 판매':'광고','기술특별관':'특별관|플랫폼','IT서비스':'IT|시스템'}
            if r['table'] in ('T32','T41') and any(word in r['label'] and not re.search(expr,content,re.I) for word,expr in patterns.items()):
                r.update(mode='hold',why='태그와 공시 행 불일치 · '+r['why'])
            elif r['table']=='T41' and 'IT서비스' in r['label']:
                r.update(mode='hold',why='IT서비스 미디어 귀속 미확정')
        for k in r['refs']:
            cell=(r['table'],k)
            if cell in seen:
                seen[cell]['mode']=r['mode']='hold'
                errors.append('중복 셀 '+str(cell))
            seen[cell]=r
    items=list(rec.values())
    for r in items:
        if r['mode']=='use':covered.update(r['ids'])
    checks=[]
    for i,(_,net,gross) in active.items():
        group=[r for r in items if r['mode']=='use' and r['p']==[i]]
        missing=[k for k,c in enumerate(children) if c.p==i and k not in covered]
        blocked=[r['ref'] for r in items if i in r['p'] and r['mode']!='use']
        checks.append(dict(p=i,missing=missing,blocked=blocked,
            net=check_basis(group,'net',net,missing,blocked),
            gross=check_basis(group,'gross',gross,missing,blocked),
            unknown_refs=[r['ref'] for r in group if r['raw'] is not None]))
    return dict(checks=checks,items=items,errors=errors)
