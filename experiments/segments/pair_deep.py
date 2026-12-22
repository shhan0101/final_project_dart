from pipeline_paths import DART_XML
from pair_workers import *
from table_search50 import clean
def targets(s,d):
    return [dict(d[r['ref']],ref=r['ref'],parent=s['ns'][r['parent']]['name']) for r in s['matched']['rows'] if not r['tags'] or 0 in r['tags'] or len(set(r['tags']))>1]
def scan(s,d,*,tree=False):
    c=s['c'];tasks=targets(s,d)
    invalid=[x for x in s['checks'] if not x['passed']]
    focus=dict(mixed=tasks,unverified=invalid,rows={r['ref']:d[r['ref']] for r in s['matched']['rows']},parents=baseinfo(s))
    if tree:
        focus.update(ir=s.get('ir_rows',{}))
    q=agent(c,81 if tree else 73,'이 문서 안에서 문자열 그대로 찾을 단어만. 연도, 긴 구절 금지. 예시 중개수수료, 멤버십, 치지직, 건설사업부문. 공시 추가탐색 담당. mixed 행을 더 쪼갤 수 있는 서비스별 매출, unverified 사업부의 귀속 근거를 찾을 구체적 검색어 최대 12개. 매출, 서비스 같은 일반어 금지. {"terms":["..."]}',dict(focus=focus,structure=s['structure']))
    terms=list(dict.fromkeys([flat(x['parent']) for x in tasks+invalid]+[flat(t) for t in q['terms'] if 2<=len(flat(t))<=35][:12]))
    terms=[z for z in terms if not re.search(r'20[0-9]{2}',z)]
    for k in list(s['matched']['rows']):
        source=k['ref'].split(':')[0]
        if source in s['ts']:
            terms.extend(re.findall(r'[가-힣]{2,}사업부문',s['ts'][source].text))
    terms=list(dict.fromkeys(terms))
    raw=(DART_XML/c/(U[c]['q3']+'.xml')).read_text('utf-8-sig')
    boundaries=[(raw.index('AASSOCNOTE="D-0-'+k+'-0"'),v) for k,v in [('2-0','사업의 내용'),('3-1','요약'),('3-2','연결'),('3-4','별도'),('3-6','기타')]]
    hits={};regions={};snips=[];texts=[];last=0
    for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',raw,re.S),1):
        texts.append(clean(raw[last:m.start()]));last=m.end()
        k='T'+str(i)
        regions[k]=next((v for p,v in reversed(boundaries) if m.start()>p),'기타')
        if k not in s['ts']:continue
        t=s['ts'][k];content=flat(t.text)
        matched=[z for z in terms if z in content]
        scale={'천원':1000,'원':1,'백만원':1000000,'억원':100000000}.get(t.unit)
        near=bool(scale and any(re.search(r'(?<![0-9])'+str(round(x['won']/scale))+r'(?![0-9])', t.text.replace(',','')) for x in tasks))
        if matched or near or any(r.startswith(k+':') for r in focus['rows']):
            hits[k]=dict(area=regions[k],unit=t.unit,terms=matched,near=near,preview=t.text[:105])
    texts.append(clean(raw[last:]))
    for i,b in enumerate(texts):
        for t in terms:
            m=re.search(r'\s*'.join(map(re.escape,t)),b)
            if m:snips.append((len(set(x for x in terms if x in flat(b))),i,b[max(0,m.start()-75):m.end()+125]))
    snippets=list(dict.fromkeys((i,b) for _,i,b in sorted(snips,reverse=True)))[:18]
    rank=sorted(hits,key=lambda k:-(20*hits[k]['near']+len(hits[k]['terms'])+3*bool(hits[k]['unit'])))
    choice=agent(c,82 if tree else 74,'공시 추가탐색. 혼합 항목별 분리 매출 또는 사업부 귀속 확인에 필요한 표 ID 선택. 별도와 연결 구별. {"tables":["T1"]}',dict(focus=focus,table_index={k:hits[k] for k in rank[:80]},text_after_table=snippets))
    chosen=list(dict.fromkeys([k for k in choice['tables'] if k in hits]+[k for k in rank if hits[k]['near']]+rank[:6]))
    docs={}
    chosen=list(dict.fromkeys([r.split(':')[0] for r in focus['rows'] if ':' in r]+chosen))
    for k in chosen:
        t=s['ts'][k];rows=[r for r in t.grid[2:] if any(z in flat(r) for z in terms)]
        docs[k]=dict(area=regions[k],unit=t.unit,pre=t.pre[-170:],rows=list(dict.fromkeys(t.grid[:2]+rows+t.grid[2:10])),post=t.post[:110])
        docs[k]['rows']=[r[:450] for r in docs[k]['rows'][:14]]
    z=agent(c,83 if tree else 75,('반드시 mixed의 ref 내부만 검토. 나열된 세부 서비스별 독립 매출액이 없으면 components 빈 배열. 대상별로 구체적 근거와 미확인 이유 및 활동 목록을 반환. 거래액·증가율·형제 항목 금지. ' if tree else '')+'공시 심층 검토. '+taxonomy+' mixed의 매출을 구체적으로 분리할 수 있는 경우만 components에 기재. 연결 당기 1~9월 누적 동일 기준의 독립적인 세부 매출만 채택, 별도·과거·거래액·통합 서비스 합계·비율 배분 금지. unverified는 회사 귀속과 그 회사의 세부사업 귀속을 구분. 표 근거 명시. {"components":[{"target":"I1","label":"","ref":"T1:R1C1","tag":1}],"evidence":[],"reason":"","missing":""}',dict(focus=focus,tables=docs,text_after_table=snippets))
    first_review=z
    if not tree and any(r.get('target') not in {x['ref'] for x in tasks} or r.get('ref')==r.get('target') for r in z['components']):
        narrowed={k:v for k,v in docs.items() if any(flat(x['parent']) in flat(' '.join(v['rows'])) or any(w in flat(' '.join(v['rows'])) for w in re.findall(r'[가-힣]{3,}',x['label'])) for x in tasks)}
        z=agent(c,76,'오직 tasks의 ref에 해당하는 한 행 내부를 분리. target은 tasks.ref 그대로. 다른 상위부문·형제항목·자기 자신 금지. 같은 연결 당기 누적 세부 매출 셀이 두 개 이상 없으면 반드시 components 빈 배열. 별도 금액은 근거 설명에서만 언급. '+taxonomy+' {"components":[{"target":"","label":"","ref":"T1:R1C1","tag":1}],"reason":"","missing":"","evidence":[]}',dict(tasks=tasks,tables=narrowed))
    result=dict(initial=first_review,focus=focus,terms=terms,scanned=len(regions),hits=list(hits),opened=list(docs),review=z,accepted={})
    for x in tasks:
        parts=[r for r in z['components'] if r['target']==x['ref']]
        values={}
        for r in parts:
            k,_,loc=r['ref'].partition(':')
            if k not in docs or regions[k]!='연결' or not re.fullmatch('R[0-9]+C[0-9]+',loc) or not 1<=r['tag']<=30:continue
            scale={'천원':1000,'원':1,'백만원':1000000,'억원':100000000}.get(docs[k]['unit'])
            m=re.search(r'\b'+loc+r'=([0-9,]+)\[누적\]', ' '.join(docs[k]['rows']))
            if m and scale:values[r['ref']]=int(m[1].replace(',',''))*scale
        if len(values)==len(parts)>=2 and len({k.split(':')[0] for k in values})==1 and abs(sum(values.values())-x['won'])*20<x['won']:
            result['accepted'][x['ref']]=[dict(**r,won=values[r['ref']]) for r in parts]
    if not tree:save(out/f'deep{c}.json',result)
    return dict(deep=result)


