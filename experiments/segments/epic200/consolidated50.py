"""2026Q3 consolidated segments. Offline prepare, capped Segment-only inference, offline audit."""
from loop_agent import Filing,sample,load,save,sha,MODEL,OpenAI,dotenv_values,ROOT,Strict,Literal,ThreadPoolExecutor,sys,time,dump
from verified_tables import DEST,c,compact,number,check,tagged,line_node
import re
from collections import defaultdict
OUT=DEST.parent/'consolidated50'
OUT.mkdir(exist_ok=True)
def extra(t):
    g=t.grid
    if not t.scale or len(g)<2:return
    for y,r in enumerate(g):
        if not y or compact(t,r[0]) not in ('순매출액','수익','영업수익','매출액','외부고객으로부터의수익'):continue
        for head in g[:y]:
            if len(head)!=len(r):continue
            roots=[];adj=[]
            for j,k in enumerate(r[1:],1):
                if not tagged(t,k,'ConsolidatedMember') or number(t,k) is None:continue
                label=head[j];s=compact(t,label)
                special=next((h[j] for h in reversed(g[:y]) if j<len(h) and re.search('미배분|중요한조정|부문간제거',compact(t,h[j]))),None)
                if special:adj.append(line_node(t,special,[k]))
                elif s and not re.search('합계|소계|총계|개월|누적|부문의합',s):roots.append(line_node(t,label,[k]))
            if len(roots)>1:yield roots,adj
    groups=defaultdict(list);labels={}
    for r in g:
        if not any(compact(t,k) in ('부문','보고부문') for k in r):continue
        for j,k in enumerate(r):
            if not tagged(t,k,'ConsolidatedMember') or number(t,k) is None:continue
            if 'SegmentsAxis' not in t.attrs[k]['ACONTEXT']:continue
            lab=next((x for x in reversed(r[:j]) if compact(t,x) and number(t,x) is None),None)
            if lab and '합계' not in compact(t,lab):
                groups[compact(t,lab)].append(k);labels[compact(t,lab)]=lab
    if len(groups)>=2:yield [line_node(t,labels[s],v) for s,v in groups.items()],[]
def prepare():
    old={x['code']:x for x in load(DEST/'candidates.json')}
    result=[]
    for d in sample():
        f=Filing(d['code']);v=old[d['code']]
        scope,m,ts,txt=c.locate(f.s,'ifrs-full_Revenue')
        assert scope=='consolidated' and v['receipt']==d['receipt'] and int(c.amount(m[2])*m[3])==v['target']
        single=re.findall(r'.{0,35}(?:단일(?:의)?|하나의|1개의?)\s*(?:영업|보고|사업)?부문.{0,65}',txt)[:4]
        plans=[];seen=set()
        def add(t,roots,adj):
            allrows=roots+adj
            if not check(roots,adj,v['target']):return
            diff=sum(x['krw'] for x in allrows)-v['target']
            if abs(diff)>t.scale*(1+len(allrows)):return
            zone=f.idx[t.number-1][3]
            if zone not in ('연결주석','본문'):return
            parts=[];labels=[];ids=[]
            for z in allrows:
                ks=[ref.split(':')[1] for ref in z['cells']]
                if not all(k in t.cells for k in ks):return
                if any(not ref.startswith(f'T{t.number}:') for ref in z['cells']):return
                if any((ctx:=t.attrs.get(k,{}).get('ACONTEXT','')) and not (ctx.startswith('CFY2026dTQA_') and 'ConsolidatedMember' in ctx) for k in ks):return
                if not all(number(t,k)!=None for k in ks) or sum(number(t,k) for k in ks)!=z['krw']:return
                if not any(c.compact(z['name'])==c.compact(n) for n in t.cells.values()):return
                ids.extend(ks);parts.append(dict(name=z['name'],krw=z['krw'],cells=z['cells']))
            sig=(t.number,tuple((z['name'],z['krw']) for z in parts))
            if sig in seen:return
            seen.add(sig)
            lines=[]
            for row in t.grid:
                s=' / '.join(dict.fromkeys(t.cells.get(k,'')[:45] for k in row if t.cells.get(k) and number(t,k) is None))
                if s and (len(lines)<5 or any(k in ids for k in row)) and s not in lines:lines.append(s[:155])
            after=c.clean(f.s[f.idx[t.number-1][1]:f.idx[t.number-1][1]+500])[:95]
            plans.append(dict(table=t.number,zone=zone,title=t.preceding[-140:],after=after,headers=lines[:8],
                 roots=parts[:len(roots)],adj=parts[len(roots):],diff=diff,unit=t.scale))
        for p in v['plans']:add(f.table(p['table']),p['roots'],p['bridges'])
        for n,(i,j,sec,z,w,h) in enumerate(f.idx,1):
            if z!='연결주석':continue
            raw=f.s[i:j]
            if 'CFY2026dTQA_' not in raw or 'SegmentsAxis' not in raw or 'Revenue' not in raw:continue
            t=f.table(n)
            if any('' in r for r in t.grid):continue
            for rr,aa in extra(t):add(t,rr,aa)
        notes=re.findall(r'.{0,15}(?:영업부문에 대한 공시|보고부문에 대한 공시|영업부문은|사업부문별|보고부문은|영업부문으로).{0,150}',txt)[:5]
        result.append(dict(**d,total=v['target'],source=m[:2],single=single,notes=notes,plans=plans))
        print(d['name'],len(plans),flush=True)
    assert len(result)==50
    save(OUT/'evidence.json',result)
if __name__=='__main__' and sys.argv[1]=='prepare':prepare()
