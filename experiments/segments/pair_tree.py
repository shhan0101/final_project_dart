"""2026Q3 pair pilot: auditable relationship input and hierarchical Agent 5."""
from pair_run import *
folder=out/'hierarchy'
folder.mkdir(exist_ok=True)
class TreeState(State,total=False):
    context:dict
    decision:dict
    audit:dict
    resolved:dict
    published:dict

def norm(x):return re.sub(r'[\s&·]','',x)
def relation_table(ts):
    for k,t in ts.items():
        if not t.grid:continue
        h=flat(t.grid[0])
        if ('사업군' in h and '주요회사명' in h) or ('서비스' in h and '주요영업' in h):
            return k,t
    raise ValueError('Missing relationship table')

def context(s):
    c=s['c'];ts=s['ts'];p=baseinfo(s);source=p[0]['source']
    t=ts[source]
    def money(loc):
        m=re.search(r'\b'+loc+'=([0-9,]+)',' '.join(t.grid))
        return int(m[1].replace(',',''))*{'백만원':10**6,'천원':10**3}[t.unit]
    if '순매출액' in t.text:
        total_ref='R4C8'
        p.append(dict(id=len(p),name='기타',won=money('R4C6'),source=source+':R4C6'))
    else:total_ref='R5C4'
    total=money(total_ref)
    if total!=sum(x['won'] for x in p):raise ValueError('Parent total')
    k,rel=relation_table(ts)
    groups={};title=''
    for row in rel.grid[1:]:
        cells={int(j):v.strip() for j,v in re.findall(r'R\d+C(\d+)=(.*?)(?= R\d+C\d+=|$)',row)}
        title=cells.get(1,title)
        groups[k+':'+row.split('C')[0]]=dict(group=title,raw=row)
    d={k:v for k,v in catalog(s).items() if v['scope']!='종속기업 요약'}
    subtotals={}
    for tid in sorted({k.split(':')[0] for k in d if ':' in k}):
        refs=[x for x in d if x.startswith(tid+':')]
        sample=refs[0];col=sample.split('C')[-1]
        for row in ts[tid].grid:
            loc=row.split('C')[0]+'C'+col;key=tid+':'+loc
            if re.search(r'C1=합\s*계',row):
                subtotals[tid]=dict(ref=key,won=cell(s,key))
            elif re.search(r'C1=',row) and re.search(loc+r'=[0-9,]+(?: |$)',row) and key not in d:
                d[key]=dict(label=row.split('=',1)[1].split(' R')[0],scope=d[sample]['scope'],won=cell(s,key))
    obj=dict(company=U[c]['name'],filing=U[c]['q3'],period='2026-01~09',unit='원',company_won=total,total_ref=source+':'+total_ref,parents=p,relation_title=rel.pre[-90:],relations=groups,source_subtotals=subtotals,leaves=d,targets=s['todo'])
    path=folder/f'{c}_relations.json';save(path,obj)
    return dict(context=read(path))

def decide(s):
    role="""Agent 5 사업군 귀속 담당. 전체 회사와 각 부문을 동시에 검토. relations 표와 leaves 원본 라벨 우선, 탐색 의견은 참고. 모든 leaves 키를 정확히 한 번씩 반환. 동일 회사라도 특정 사업이 별도 사업군에 명시되면 그 사업의 명시적 귀속 우선. 사업군과 매출부문명이 대응하지 않으면 parent=-1로 두고 근거 relation 키는 보존. 기타로 임의 이동 금지. 연결 IR은 표에 주어진 parent 명 그대로. 다른 부문을 중복 합산하지 말 것. 계산은 Python 전담. 금액 유사성으로 귀속 금지. 태그는 광고·콘텐츠 15, C2C 13, 클라우드 4, 혼합 서비스 0, 하위 기타 30. """+taxonomy+""" JSON {"assignments":[{"ref":"원본키","parent":0,"relation":"T번호:R번호","tags":[1],"why":"짧은 설명"}]}"""
    z=agent(s['c'],80,role,dict(tree=s['context'],analysis=s['items'],search=s['board']))
    save(folder/(s['c']+'_decision.json'),z)
    return dict(decision=z)
def resume(c):
    old=read(out/f'result{c}.json')
    return dict(c=c,**prepare(dict(c=c)),**{k:old[k] for k in ['todo','items','board']})

def compare(actual,base):
    delta=actual-base
    return dict(base=base,computed=actual,delta=delta,pct=100*delta/base if base else None,within5=bool(base and abs(delta)*20<abs(base)))
def audit(s):
    obj=s['context'];d=obj['leaves'];rows=s['decision']['assignments']
    if len(rows)!=len(d) or {x['ref'] for x in rows}!=set(d):raise ValueError('duplicate or missing reference')
    parents={x['id']:x for x in obj['parents']}
    grouped={i:[] for i in parents};unmapped=[]
    for r in rows:
        i=r['parent'];k=r['ref'];v=d[k];group=obj['relations'][r['relation']]['group']
        mapped=[j for j,n in parents.items() if norm(n['name'])==norm(group)]
        if mapped!=([i] if i!=-1 else []):raise ValueError(('group conflict',k,group,i))
        if 'parent' in v and norm(v['parent'])!=norm(group):raise ValueError('IR mismatch')
        if i==-1:unmapped.append(dict(ref=k,group=group,won=v['won']))
        else:grouped[i].append(k)
    subs={}
    for tid,total in obj['source_subtotals'].items():
        value=sum(v['won'] for k,v in d.items() if k.startswith(tid+':'))
        subs[tid]=compare(value,total['won'])
        if value!=total['won']:raise ValueError(('source mismatch',tid))
    checks=[]
    for i,ks in grouped.items():
        n=parents[i];active=i in obj['targets']
        if active and not ks:raise ValueError('empty group')
        if not ks:continue
        a=sum(d[k]['won'] for k in ks)
        checks.append(dict(id=i,name=n['name'],refs=ks,used=active,mode='IR' if all('parent' in d[k] for k in ks) else 'affiliate',**compare(a,n['won'])))
    # Keep unsplit parent amounts exactly once. Never add source subtotals.
    base=sum(n['won'] for n in parents.values())
    hypothetical=base+sum(x['delta'] for x in checks if x['used'])
    if base!=obj['company_won']:raise ValueError('parent sum mismatch')
    return dict(audit=dict(subtotals=subs,unmapped=unmapped,by_parent=checks,
        reported=compare(base,obj['company_won']),replaced=compare(hypothetical,obj['company_won']),
        mixed=[r['ref'] for r in rows if not r['tags'] or 0 in r['tags'] or len(r['tags'])>1]))
def mixed_search(s):
    obj=s['context']
    rows=[r for r in s['decision']['assignments'] if r['ref'] in s['audit']['mixed']]
    if not rows:raise ValueError('Missing mixed target')
    leaves={r['ref']:dict(obj['leaves'][r['ref']]) for r in rows}
    for r in rows:
        leaves[r['ref']]['parent']=obj['relations'][r['relation']]['group']
    ir=pack(s)[1].get('rows',{})
    work=dict(s,checks=[],matched=dict(rows=rows),structure=obj['relations'],
              ir_rows={k:dict(q1_q2_q3_억원=ir[k][2:]) for k in leaves if k in ir})
    return scan(work,leaves,tree=True)

def finalize(s):
    a=s['audit'];obj=s['context'];deep=s.get('deep',{})
    requested=set(a['mixed'])
    if requested!={x['ref'] for x in deep.get('focus',{}).get('mixed',[])}:
        raise ValueError('Mandatory follow-up missing')
    accepted=deep.get('accepted',{})
    seen=set(obj['leaves']);final=[];unresolved=[];deltas={}
    for r in s['decision']['assignments']:
        k=r['ref'];v=obj['leaves'][k];i=r['parent']
        parts=accepted.get(k,[])
        if parts:
            refs={x['ref'] for x in parts}
            if k not in requested or len(refs)!=len(parts) or len(refs)<2 or seen & refs or any(x['target']!=k for x in parts):
                raise ValueError('Duplicate or unrelated child')
            check=compare(sum(x['won'] for x in parts),v['won'])
            if not check['within5']:raise ValueError('Mixed total mismatch')
            seen.update(refs)
            deltas[i]=deltas.get(i,0)+check['delta']
            final.extend(dict(parent=i,source=k,ref=x['ref'],won=x['won'],label=x['label'],tags=[x['tag']],status='재탐색 분리') for x in parts)
        else:
            if k in requested:unresolved.append(k)
            final.append(dict(parent=i,source=k,ref=k,won=v['won'],label=v['label'],tags=r['tags'],status='재탐색 완료 · 개별 금액 미확인' if k in requested else '기존 판정'))
    checks=[dict(name=x['name'],**compare(x['computed']+deltas.get(x['id'],0),x['base'])) for x in a['by_parent'] if x['used']]
    company=compare(obj['company_won']+sum(x['delta'] for x in checks),obj['company_won'])
    return dict(resolved=dict(rows=final,remaining=unresolved,checks=checks,company=company,review=deep))
from pydantic import BaseModel, Field, ConfigDict, model_validator
from typing import Literal
class FinalRow(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    parent:int=Field(ge=0)
    business:str=Field(min_length=1)
    ref:str=Field(min_length=1)
    label:str=Field(min_length=1)
    won:int=Field(gt=0)
    tag:int=Field(ge=1,le=30)
    theme:str
    sub_tags:list[int]=Field(default_factory=list)
    method:Literal['대표테마','대표 추정','단일 태그' ,'세부 판정','재탐색 분리','혼합 매출 기타 배정']
    @model_validator(mode='after')
    def validate_theme(self):
        if (len(set(self.sub_tags))!=len(self.sub_tags) or self.tag in self.sub_tags
            or any(not 1<=t<=30 for t in self.sub_tags)
            or bool(self.sub_tags)!=(self.method in ('대표테마','대표 추정'))):
            raise ValueError("invalid secondary themes")
        if self.theme!=names[self.tag] or (self.method=='혼합 매출 기타 배정' and self.tag!=30):
            raise ValueError('theme mismatch')
        return self
class FinalOutput(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    company:str
    reported_won:int
    difference_won:int
    rows:list[FinalRow]=Field(min_length=1)
    @model_validator(mode='after')
    def validate_ledger(self):
        if len({r.ref for r in self.rows})!=len(self.rows):raise ValueError('duplicate')
        if sum(r.won for r in self.rows)!=self.reported_won+self.difference_won:raise ValueError('amount missing')
        return self

def close_mixed(s):
    z=s['resolved'];fallback=set(z['remaining']);rows=[]
    for raw in z['rows']:
        r=raw.copy()
        if r['ref'] in fallback:
            if not z['review'] or r['ref'] not in s['audit']['mixed']:raise ValueError('search required')
            r.update(tags=[30],status='혼합 매출 기타 배정')
        rows.append(r)
    return dict(resolved=dict(z,rows=rows,remaining=[],fallback=sorted(fallback)))

def enforce(s):
    z=s['resolved'];obj=s['context'];rows=[]
    if z['remaining']:raise ValueError('pending')
    def add(n,ref,label,won,tags,method):
        if len(tags)!=1 or type(tags[0])!=int or not 1<=tags[0]<=30:raise ValueError('single tag required')
        rows.append(FinalRow(parent=n['id'],business=n['name'],ref=ref,label=label,won=won,tag=tags[0],theme=names[tags[0]],method=method))
    single={x['id']:x['tags'] for x in s['items']}
    for r in z['rows']:
        if len(r['tags'])!=1 or type(r['tags'][0])!=int or not 1<=r['tags'][0]<=30:raise ValueError('invalid detail tag')
    for n in obj['parents']:
        i=n['id']
        if i not in obj['targets']:
            add(n,n['source']+'#'+str(i),n['name'],n['won'],[30] if '기타' in n['name'] else single[i],'단일 태그')
        else:
            group=[r for r in z['rows'] if r['parent']==i]
            if not group:raise ValueError('missing parent')
            for r in group:
                add(n,r['ref'],r['label'],r['won'],r['tags'],'세부 판정' if r['status']=='기존 판정' else r['status'])
    validated=FinalOutput(company=obj['company'],reported_won=obj['company_won'],difference_won=z['company']['delta'],rows=rows)
    return dict(published=validated.model_dump())

def run_tree(c):
    g=StateGraph(TreeState)
    for f in [context,decide,audit]:g.add_node(f.__name__,f)
    g.add_edge(START,'context');g.add_edge('context','decide');g.add_edge('decide','audit');g.add_node('mixed_search',mixed_search)
    g.add_node('finalize',finalize)
    g.add_conditional_edges('audit',lambda s:'mixed_search' if s['audit']['mixed'] else 'finalize')
    g.add_edge('mixed_search','finalize');g.add_node('close_mixed',close_mixed)
    g.add_node('enforce',enforce)
    g.add_conditional_edges('finalize',lambda s:'close_mixed' if s['resolved']['remaining'] else 'enforce')
    g.add_edge('close_mixed','enforce');g.add_edge('enforce',END)
    s=g.compile().invoke(resume(c))
    save(folder/f'{c}_checks.json',s['audit'])
    save(folder/f'{c}_review.json',s['resolved'])
    save(folder/f'{c}_final.json',s['published'])
    return s
def report():
    costs=[];detail=[];checks=[];ledger=[]
    save(folder/"schema.json",FinalOutput.model_json_schema())
    for c in pair:
        s=run_tree(c);name=U[c]['name'];obj=s['context'];a=s['audit']
        for x in s['published']['rows']:ledger.append([name,x['business'],x['label'],x['won'],x['tag'],x['theme'],x['method'],x['ref']])
        original={r['ref']:r for r in s['decision']['assignments']}
        for r in s['resolved']['rows']:
            k=r['ref'];ori=original[r['source']];v=dict(obj['leaves'][r['source']],**r)
            rel=obj['relations'][ori['relation']]
            r['relation']=ori['relation']
            r['why']=r['status']+' · '+ori['why'] if k==r['source'] and k not in s['resolved'].get('fallback',[]) else r['status']
            detail.append([name,v['scope'],v['label'],v['won'],k,rel['group'],r['relation'],','.join(names[j] for j in r['tags']),'상위 대응 미확인' if r['parent']==-1 else '세부합산' if r['parent'] in obj['targets'] else '참고만',r['why']])
        for label,x in [(k+' 원표',v) for k,v in a['subtotals'].items()]+[(v['name'],v) for v in a['by_parent'] if v['used']]+[('전사 공시 합계',a['reported']),('전사 복수태그 부문 대체 시',a['replaced'])]:
            checks.append([name,label,x['base'],x['computed'],x['delta'],x['pct'],x['within5']])
        usage=[read(f)['usage'] for f in out.glob(f'{c}_8[0123].json')]
        i,o,w,r=[sum(u.get(key,u['input_tokens_details'].get(key,0)) for u in usage) for key in ['input_tokens','output_tokens','cache_write_tokens','cached_tokens']]
        usd=(.1*(i-w-r)+.125*w+.01*r+.5*o)/1e6
        costs.append([name,i,o,usd,usd*1400])
    print(costs)
    for file,h,data in [('final','기업 사업부 항목 금액원 태그번호 테마 분류근거 원본키',ledger),('assignments','기업 출처 구분 금액원 원본키 사업군 근거 태그 사용 판단',detail),('checks','기업 검산 기준원 계산원 차액원 오차율퍼센트 5퍼센트미만',checks),('cost','기업 입력 출력 USD 원화1400',costs)]:
        with open(folder/(file+'.csv'),'w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(h.split());writer.writerows(data)
if __name__=='__main__':report()
