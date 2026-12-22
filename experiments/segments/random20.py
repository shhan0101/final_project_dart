from theme_ledger import ledger, representative, valid_tag, check
from pair_tree import FinalOutput,FinalRow
from tf50 import *
from tf50_split import needs_search,prompt2
from langgraph.graph import StateGraph,START,END
from typing import TypedDict
from table_search50 import clean
P=Path('results/theme_random20')
cache20=P/'api';cache20.mkdir(exist_ok=True)
cs=read(P/'sample.json')['codes']
class Batch(TypedDict,total=False):
    replay:bool
    ranked:dict
    proposals:dict
    c:str
    ts:dict
    ctx:dict
    items:list
    todo:list
    stage:int
    found:dict
    pending:list
    decision:dict
    final:dict
def luna(c,key,msg,payload):
    if not 1<=key<=20:raise ValueError('budget')
    return ask(c,key,msg,payload,cache20)
def initial(s):
    c=s['c'];a=read(W/'output'/(c+'.json'));total=a['statement']['TQA'];ts=index(dict(code=c))['tables']
    rr=[r for r in rows if r[0]==c]
    adj=[r for r in rr if int(r[7])<0 or re.search('조정|제거|상계',r[6])]
    data=[r for r in rr if r not in adj and int(r[7])>0]
    ns=normalize(data,ts)
    if not ns:
        for k,t in ts.items():
            if '영업수익' in t.text[:140] and f'{total//1000:,}' in t.text[:180]:
                loc=next(h for h in re.findall(r'(R\d+C\d+)='+f'{total//1000:,}'+r'\[누적\]',' '.join(t.grid)) if amount(t,h)==total)
                ns=[dict(name='전사 영업수익',table=k,refs=[k+':'+loc],won=total,basis='전사 대체',children=[])]
                break
    assert ns
    for i,n in enumerate(ns):n['id']=i
    rel={};docs={}
    src=list(dict.fromkeys(n['table'] for n in ns))
    for k in src:docs[k]=ts[k].grid[:30]
    for k,t in ts.items():
        if re.search('주요회사명|주요사업내용|주요사업부문|주요영업|주요제품|주요품목|사업부문.{0,20}(?:회사명|대상회사|사업내용)|영업부문정보',flat(t.text[:180])) and len(rel)<6:rel[k]=t.text[:950]
    f=Filing(c,U[c]['q3'],extra_revenue=True)
    for k,(title,txt,*_) in f.sections.items():
        if k.startswith('II') and re.search('개요|제품|서비스|사업현황',title) and txt:docs[k]=txt[:950]
        if len(docs)>=len(src)+3:break
    for t in f.ranked:
        if t.id not in src and t.section.startswith('II') and re.search('주요제품|매출유형|품목|주요사업|주요서비스',flat(t.text[:240])):
            docs[t.id]=t.text[:950]
            if len(docs)>=len(src)+5:break
    obj=dict(company=U[c]['name'],receipt=U[c]['q3'],scope=a['statement']['scope'],total=total,parents=ns,adjustments=[dict(name=r[6],won=int(r[7]),ref=r[11]) for r in adj],relations=rel,evidence=docs)
    save(P/(c+'_context.json'),obj)
    return dict(ctx=obj,ts=ts)
def tag(s):
    c=s['c'];x=s['ctx']
    prompt=prompt1
    if not s.get('replay'):
        prompt=prompt.replace('별도 매출로 나뉘는 서로 다른 사업에만','금액 분리 여부와 무관하게 서로 다른 실제 사업에는').replace('구체적 제품별 분리 가능한 테마가 다를 때만 복수.', '금액을 분리할 수 없어도 복수 사업은 tags에 대표 먼저, 나머지 서브 순으로 기재하고 근거를 제시.')
    z=luna(c,1,prompt+' parents는 객체 배열. 모든 id별 하나의 items. 기타 포함 사업부는 30. 품목이나 서비스 기준이 아닌 지역, 전사, 수익유형 구분일 때는 실제 영업 내용을 확인하고 복합이면 복수, 불확실하면 0.',x)
    by={};ranked={}
    for item in z.get('items',z.get('parents',[])):
        ii=item.get('id')
        if ii is None:
            ii=next(n['id'] for n in x['parents'] if n['refs']==item.get('refs'))
        parts=item.get('items') or ([item] if 'tags' in item else item.get('children',[]))
        old=by.setdefault(ii,dict(id=ii,tags=[],why='',source=''))
        for part in parts:
            if not isinstance(part.get('tags'),list) or any(type(t) is not int or not 0<=t<=30 for t in part['tags']):
                continue
            ranked.setdefault(ii,[]).extend(part['tags'])
            old['tags']=sorted(set(old['tags']+part.get('tags',[])))
            old['why']+=part.get('why','')
            old['source']+=str(part.get('source',''))
    for r in x['parents']:
        i=r['id']
        if '기타' in flat(r['name']):by[i]=dict(id=i,tags=[30],why='기타 명시')
        elif i not in by or not by[i]['tags']:by[i]=dict(id=i,tags=[0],why='응답 누락')
    items=[by[n['id']] for n in x['parents']]
    todo=[r['id'] for r in items if needs_search(r)]
    save(P/(c+'_tags.json'),items)
    print(c,x['company'],[r['tags'] for r in items],flush=True)
    return dict(items=items,ranked=ranked,proposals={},todo=todo,pending=todo,found={},stage=0)
def first20(c):
    s=dict(c=c);s.update(initial(s));tag(s)
if __name__=='__main__' and '--first' in sys.argv:batch(first20,cs[2:])
def explore(s):
    x=s['ctx'];c=s['c'];ts=s['ts'];stage=s['stage']+1
    if s.get('replay') and stage==2 and not (cache20/f'{c}_3.json').exists():
        return dict(stage=stage,decision=dict(answer={'items':[]},opened=[],shown={},terms=[],scanned=0))
    ids=s['pending'];ns=[x['parents'][i] for i in ids]
    keywords=[flat(n['name']) for n in ns]
    for i in ids:keywords+=re.findall('[가-힣A-Za-z]{3,}',s['items'][i]['why'])[:10]
    prev=s.get('decision',{})
    if stage==2:keywords+=prev.get('terms',[])
    src={n['table'] for n in ns};rank=[]
    for k,t in ts.items():
        text=flat(t.text);header=flat(t.pre[-90:]+t.text[:300])
        hits=sum(w in text for w in set(keywords) if len(w)>=2)
        sales=bool(re.search('영업수익|부문수익|주요제품|매출실적|매출액|영업부문|제품매출|수익의구분|매출유형|고객과의계약',header))
        if not (sales or hits or k in src):continue
        score=8*sales+min(10,hits)+40*(k in src)+4*bool(t.unit)
        if stage==2 and k in prev['opened'] and k not in src:score-=12
        rank.append((-score,k))
    docs={}
    for _,k in sorted(rank):
        t=ts[k];grid=t.grid
        if not grid:continue
        relevant=[r for r in grid[3:] if any(w in flat(r) for w in keywords) or '매출' in r]
        rows0=list(dict.fromkeys(grid[:3]+relevant+grid[3:12]))[:20]
        docs[k]=[t.unit,t.pre[-120:],[r[:430] for r in rows0],t.post[:80]]
        if len(str(docs))>15500:break
    payload=dict(company=x['company'],scope=x['scope'],company_total=x['total'],parents=ns,other_parents=[[n['name'],n['won']] for n in x['parents']],relations=x['relations'],targets=ids,classification=[s['items'][i] for i in ids],tables=docs)
    if stage==2:payload.update(previous=prev['answer'])
    prompt=prompt2
    if not s.get('replay'):
        prompt=prompt.replace('주된 한 가지 테마로 정당하게 귀속 가능하면','실제 단일 사업임을 확인한 경우만')
        prompt+=' 혼합이면 single=0. 세부금액이 없으면 primary에 대표 번호, secondary에 실제 병행 사업의 서브 번호 배열, evidence에 부모 사업을 입증하는 열린 표의 T번호:R행C열, why에 선정 이유를 필수 기재. 분리 가능하면 parts 우선. 단일도 evidence,why 필수.'
    z=luna(c,stage+1,prompt+' 대상 id마다 결과 한개. JSON 최상위 키 items와 추가 탐색용 terms(단어 배열). 원본 표에서 한 테마임이 명백할 때만 single 1~30. 분리 곤란한 혼합은 single 0. 부모와 범위 다르면 합산 금지. 원표 구조와 사업군별 귀속을 검토. 전사 영업수익 대체행도 동일. '+('다른 표까지 추가로 재탐색하고 근거를 명시.' if stage==2 else ''),payload)
    shown={k:re.findall(r'R\d+C\d+(?==)', ' '.join(d[2])) for k,d in docs.items()}
    decision=dict(answer=z,opened=list(docs),shown=shown,terms=z.get('terms',[]),scanned=len(ts))
    save(P/f'{c}_search{stage}.json',decision)
    return dict(stage=stage,decision=decision)
def verify(s):
    proposals=dict(s.get("proposals",{}))
    found=dict(s['found']);ts=s['ts'];used={p['ref'] for parts in found.values() for p in parts}
    x=s['ctx'];z=s['decision']['answer'];pending=[]
    for i in s['pending']:
        n=x['parents'][i];r=next((a for a in z.get('items',[]) if a.get('id')==i),{})
        tagid=r.get('single',0)
        if not isinstance(r.get('parts',[]),list):r=dict(r,parts=[])
        full=str(r.get('scope','')).lower()=='full'
        reason=str(r.get('why') or '').strip()
        evidence=r.get('evidence') or ''
        if not evidence and r.get('parts') and isinstance(r['parts'][0],list) and r['parts'][0]:
            evidence=r['parts'][0][0]
        proved=False
        if full and reason and isinstance(evidence,str) and evidence.count(':')==1:
            k,h=evidence.split(':')
            if k in s['decision']['opened'] and k in ts:
                _=ts[k].grid
                proved=bool(ts[k].cells.get(h)) and h in s['decision']['shown'][k]
        extra=r.get('secondary',[])
        if not isinstance(extra,list):extra=[]
        original=s['ranked'].get(i,[])
        choices=list(dict.fromkeys(t for t in original+extra if valid_tag(t)))
        preferred=tagid if valid_tag(tagid) else r.get('primary')
        if proved and valid_tag(preferred) and preferred!=30:
            if len(set(choices+[preferred]))>1:
                proposals[i]=(choices,preferred,reason+' · '+evidence)
            elif tagid==preferred and len(r['parts'] if 'parts' in r else [])<=1:
                found[i]=[dict(won=n['won'],label=n['name'],tag=tagid,ref='+'.join(n['refs']),method='세부 판정',reason=reason+' · '+evidence)]
                continue
        parts=[]
        try:
            for ref,label,j in r.get('parts',[]):
                k,h=ref.split(':')
                if k not in s['decision']['opened'] or h not in s['decision']['shown'][k] or ref in used or ref in n['refs'] or type(j)!=int or not 1<=j<=30:raise ValueError
                value=amount(ts[k],h)
                if value<=0:raise ValueError
                parts.append(dict(won=value,label=label,tag=j,ref=ref,method='재탐색 분리',reason=r.get('why','')))
        except (ValueError,KeyError,IndexError,TypeError,AttributeError,ArithmeticError):parts=[]
        if len(parts)>=2 and len(set(p['ref'] for p in parts))==len(parts) and full and reason and check(sum(p['won'] for p in parts),n['won'],5)['status']=='통과':
            found[i]=parts;used.update(p['ref'] for p in parts)
        elif i in proposals and (s['stage']==2 or s.get('replay') and valid_tag(tagid)):
            candidates,preferred,why=proposals[i]
            j,subs,method=representative(candidates,preferred)
            found[i]=[dict(won=n['won'],label=n['name'],tag=j,sub_tags=subs,method=method,ref='+'.join(n['refs']),reason=why)]
        else:pending.append(i)
    return dict(found=found,pending=pending,proposals=proposals)
def search20(c):
    s=dict(c=c);s.update(initial(s));s.update(tag(s))
    while s['pending'] and s['stage']<2:
        s.update(explore(s));s.update(verify(s))
    print('reviewed',c,s['pending'],flush=True)
if __name__=='__main__' and '--search' in sys.argv:batch(search20,cs[2:])
def close(s):
    x=s['ctx'];c=s['c'];led=[];notes={};fallback=0
    for n in x['parents']:
        i=n['id'];parts=s['found'].get(i)
        if not parts:
            forced=i in s['pending']
            if forced and s['stage']!=2:raise ValueError('missing search')
            subs=[]
            j=30 if forced else s['items'][i]['tags'][0]
            why=s['items'][i]['why']
            if forced:why=next((r.get('why','') for r in s['decision']['answer'].get('items',[]) if r.get('id')==i),why)
            method='단일 태그'
            if forced:
                ranked=s['ranked'].get(i,[])
                j,subs,method=representative(ranked)
                if not subs:
                    j=30;fallback+=1
                else:
                    why=('기존 후보 순서에 따른 임시 대표. ' if s.get('replay') else '최초 분류의 대표 후보. ')+s['items'][i]['why']+' '+str(why)
            parts=[dict(sub_tags=subs,label=n['name'],ref='+'.join(n['refs']),tag=j,won=n['won'],method=method,reason=why)]
        for r in parts:
            j=r['tag'];notes[r['ref']]=r['reason']
            led.append(FinalRow(parent=i,business=n['name'],label=r['label'],won=r['won'],tag=j,theme=names[j],sub_tags=r.get('sub_tags',[]),method=r['method'],ref=r['ref']))
    adj=sum(v['won'] for v in x['adjustments'])
    reported=x['total']
    reconciliation=ledger(x['parents'],[v.model_dump() for v in led],x['adjustments'],reported)
    valid=FinalOutput(company=x['company'],reported_won=reported,difference_won=reconciliation['assigned']-reported,rows=led)
    final=valid.model_dump()
    final.update(reasons=notes,adjustments=x['adjustments'],adjustment_won=adj,reconciliation=reconciliation,net_difference=reconciliation['company']['gap'],targets=len(s['todo']),forced=fallback)
    save(P/(c+'_final.json'),final)
    return dict(final=final)
def go(c,replay=False,context=None):
    g=StateGraph(Batch)
    if context is None:g.add_node('initial',initial)
    else:g.add_node('initial',lambda s:dict(ctx=context,ts=index(dict(code=c))['tables']))
    for f in [tag,explore,verify,close]:g.add_node(f.__name__,f)
    g.add_edge(START,'initial');g.add_edge('initial','tag')
    g.add_conditional_edges('tag',lambda s:'explore' if s['pending'] else 'close')
    g.add_edge('explore','verify')
    g.add_conditional_edges('verify',lambda s:'explore' if s['pending'] and s['stage']<2 else 'close')
    g.add_edge('close',END)
    return g.compile().invoke(dict(c=c,replay=replay))['final']
def writecsv(file,titles,data):
    with open(P/file,'w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(titles.split());w.writerows(data)
def report20():
    detail=[];summary=[];adjust=[];costs=[]
    for c in cs:
        fixed=c in cs[:2]
        if fixed:
            import pair_tree
            s=pair_tree.run_tree(c);z=s['published'];obj=s['context']
            reported=read(W/'output'/(c+'.json'))['statement']['TQA']
            z.update(targets=len(obj['targets']),adjustment_won=0,adjustments=[],reasons={v['ref']:v['why'] for v in s['decision']['assignments']},net_difference=sum(r['won'] for r in z['rows'])-reported,forced=len(s['resolved'].get('fallback',[])))
            save(P/(c+'_final.json'),z)
            scope='연결';basis='고정 · 기존 검산 재실행'
        else:
            z=read(P/(c+'_final.json'));obj=read(P/(c+'_context.json'));scope=obj['scope'];reported=obj['total']
            labels=set(n['name'] for n in obj['parents'])
            basis='지역 구분' if labels<={'국내사업','해외사업','한국','외국'} else '전사 대체' if '전사 영업수익' in labels else '수익 유형' if any('고객과의 계약' in t for t in labels) else '사업·품목'
        name=U[c]['name'];link='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+U[c]['q3']
        for r in z['rows']:
            detail.append([name,c,r['business'],r['label'],r['won'],r['tag'],r['theme'],r['method'],r['ref'],z['reasons'].get(r['ref'],''),link])
        for r in z['adjustments']:adjust.append([name,c,r['name'],r['won'],r['ref']])
        error=z['net_difference']/reported*100;others=sum(r['won'] for r in z['rows'] if r['tag']==30)
        forced=sum(r['won'] for r in z['rows'] if r['method']=='혼합 매출 기타 배정')
        us=[read(f)['usage'] for f in cache20.glob(c+'_*.json')]
        i,o,w,r=[sum(u.get(key,u['input_tokens_details'].get(key,0)) for u in us) for key in ['input_tokens','output_tokens','cache_write_tokens','cached_tokens']]
        usd=(.1*(i-w-r)+.125*w+.01*r+.5*o)/1e6
        costs.append([name,len(us),i,o,usd,usd*1400])
        summary.append([name,c,basis,scope,reported,sum(r['won'] for r in z['rows']),z['adjustment_won'],z['net_difference'],round(error,7),len(z['rows']),z['targets'],z['forced'],others,forced,', '.join(dict.fromkeys(r['theme'] for r in z['rows'])),link])
    writecsv('summary.csv','기업 코드 유형 범위 전사기준원 분류행합원 조정원 차이원 차이율퍼센트 최종행 재탐색대상 강제기타행 기타전체원 강제기타원 테마 공시',summary)
    writecsv('detail.csv','기업 코드 상위 구분 매출원 태그번호 테마 처리 근거키 판단 공시',detail)
    writecsv('adjust.csv','기업 코드 조정명 금액원 근거키',adjust)
    writecsv('cost.csv','기업 신규호출 입력 출력 추정USD 추정원',costs)
    print('summary',len(summary),len(detail),[sum(x[j] for x in summary) for j in [10,11,13]],[sum(x[j] for x in costs) for j in range(1,6)])
    for x in summary:print(x[0],x[8:12],x[-2])
if __name__=='__main__' and '--all' in sys.argv:
    batch(go,cs[2:]);report20()
