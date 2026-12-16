"""Parent-only evidence paths. No benchmark values or company-specific rules."""
from verified_tables import c,compact,number,line_node,check,tagged,matrix
from collections import defaultdict
import re

def balanced(t,roots,target,adj=()):
    return bool(t.scale and check(roots,list(adj),target) and
        abs(sum(z['krw'] for z in roots+list(adj))-target)<=t.scale*(1+len(roots)+len(adj)))

def annual(t,k):
    a=t.attrs.get(k,{})
    ctx=a.get('ACONTEXT','')
    return ctx.startswith('CFY2026dTQA_') and '_SeparateMember' in ctx and number(t,k) is not None

def repeated(t,target):
    g=t.grid
    if len(g)<5 or len(g[1])<6 or compact(t,g[1][5])!='누적':return []
    if not all(len(r)>5 for r in g) or number(t,g[-1][5])!=target:return []
    if compact(t,g[-1][0])!='제품과용역합계':return []
    parts=defaultdict(list);labels={};blocks=set();running=[];seen=set()
    for r in g[2:-1]:
        k=r[5];block=compact(t,r[1]);label=compact(t,r[3])
        if label=='부문합계':
            if not running or sum(running)!=number(t,k) or block in blocks:return []
            blocks.add(block);running=[];continue
        if compact(t,r[2])!='부문' or (block,label) in seen:return []
        seen.add((block,label))
        if not compact(t,k):continue
        if not tagged(t,k,'SeparateMember') or 'SegmentsAxis' not in t.attrs[k]['ACONTEXT']:return []
        running.append(number(t,k));parts[label].append(k);labels[label]=r[3]
    if running or len(blocks)<2:return []
    return [line_node(t,labels[l],ks) for l,ks in parts.items()]

def body(t,before,after,target,name):
    g=t.grid
    if not t.scale or len(g)<3:return
    h=[compact(t,k) for k in g[0]]
    if not any('2026년3분기' in x for x in h):return
    if '별도재무제표기준' in after[:55] and '부문별' in before[-90:] and len(h)>1 and '2026년3분기' in h[1] and compact(t,g[1][1])=='매출액':
        if compact(t,g[-1][0]) in ('계','합계') and all(len(r)>1 and compact(t,r[0]).endswith('부문') and number(t,r[1]) is not None for r in g[3:-1]):
            roots=[line_node(t,r[0],[r[1]]) for r in g[3:-1]]
            if sum(z['krw'] for z in roots)==number(t,g[-1][1]):yield '부문별 검산','본문 별도 사업부 표',roots
    if '별도기준' in before[-60:] and name in before[-100:] and h[:3]==['매출유형','품목','품목'] and '2026년3분기' in h[3]:
        roots=[]
        for r in g[1:]:
            if compact(t,r[2])=='합계' and compact(t,r[0])!='합계' and number(t,r[3]) is not None:
                roots.append(line_node(t,r[1],[r[3]]))
        if len(roots)>1:yield '대체 후보','별도 품목별 합계',roots
    if h[1:3]==['법인','사업부문'] and '2026년3분기' in h[6:7]:
        roots=[]
        for r in g[1:]:
            if len(r)>6 and re.sub('㈜|주식회사|\\(주\\)','',compact(t,r[1]))==c.compact(name) and compact(t,r[5])=='소계' and number(t,r[6]) is not None:
                roots.append(line_node(t,r[2],[r[6]]))
        if roots:yield '대체 후보','본사 법인 행의 사업부 소계 · 공식 부문 여부 검토',roots

def more(x,ts,raw,extra):
    target=x['target']
    if not target:return []
    out=[]
    def add(t,status,reason,roots,adj=()):
        if balanced(t,roots,target,adj):
            out.append(dict(table=t.number,status=status,reason=reason,roots=roots,adj=list(adj)))
    start=raw.index('AASSOCNOTE="D-0-3-5-0"')
    end=raw.index('AASSOCNOTE="D-0-3-6-0"',start)
    prefix=raw[:raw.index('AASSOCNOTE="D-0-3-2-0"')]
    for j,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',prefix,re.S),1):
        if '2026년3분기' not in c.compact(c.clean(m[0][:4200])):continue
        before=c.compact(c.clean(prefix[max(0,m.start()-1800):m.start()]))
        after=c.compact(c.clean(prefix[m.end():m.end()+350]))
        if '별도' not in before[-100:]+after[:60] and '법인' not in m[0][:3000]:continue
        t=c.table(prefix.count('<TABLE ',0,m.start())+1,m[0],prefix[m.start()-1200:m.start()])
        for status,reason,roots in body(t,before,after,target,x['name']):add(t,status,reason,roots)
    notes=dict(ts)
    for m in re.finditer(r'<TABLE .*?</TABLE>',raw[start:end],re.S):
        if 'CFY2026dTQA_' not in m[0] or 'SeparateMember' not in m[0] or 'ifrs-full_Revenue' not in m[0]:continue
        at=start+m.start();j=raw.count('<TABLE ',0,at)+1
        if j not in notes:notes[j]=c.table(j,m[0],raw[at-1200:at])
    contracts={}
    for t in notes.values():
        g=t.grid
        if t.scale and len(g)==6 and all(len(r)==3 for r in g) and compact(t,g[2][-1])=='누적' and compact(t,g[3][0])=='고객과의계약에서생기는수익' and compact(t,g[4][0]).startswith('기타원천으로부터의수익') and all(annual(t,r[-1]) for r in g[3:]):
            sub,other,total=[number(t,r[-1]) for r in g[3:]]
            if sub+other==total and abs(total-target)<=t.scale:
                contracts[sub]=(t.number,line_node(t,g[4][0],[g[4][-1]]))
    for t in notes.values():
        if not t.scale or len(t.grid)<2:continue
        g=t.grid
        roots=repeated(t,target)
        if roots:add(t,'부문별 검산','제품·용역별 부문 소계 교차검산',roots)
        for roots,adj,method in matrix(t,target,'SeparateMember'):
            if re.search('제품별|품목별|상품별',t.preceding) or any('제품과용역' in compact(t,k) for r in g[:4] for k in r):
                if len(roots)>1 and not adj:add(t,'대체 후보','품목·서비스별 매출',roots)
        if len(g)==2 and len(g[0])==len(g[1]) and compact(t,g[0][-1])=='제품과용역합계' and all(tagged(t,k,'SeparateMember') for k in g[1][1:]):
            add(t,'대체 후보','서비스·매출유형 후보',[line_node(t,l,[k]) for l,k in zip(g[0][1:-1],g[1][1:-1])])
        if len(g)>4 and all(len(r)==4 for r in g) and compact(t,g[1][-1])=='누적' and compact(t,g[0][-1])=='고객과의계약에서생기는수익' and number(t,g[-1][-1]) in contracts:
            sub=number(t,g[-1][-1])
            if all(annual(t,r[-1]) for r in g[2:-1]) and sum(number(t,r[-1]) for r in g[2:-1])==sub and any('라이선스' in compact(t,r[1]) for r in g[2:-1]):
                ref,other=contracts[sub]
                add(t,'대체 후보',f'매출유형 및 T{ref} 기타원천',[line_node(t,r[1],[r[-1]]) for r in g[2:-1]]+[other])
        if len(g)>5 and all(len(r)==4 for r in g) and compact(t,g[2][3])=='누적' and compact(t,g[3][0])=='수익' and annual(t,g[3][3]) and abs(number(t,g[3][3])-target)<=t.scale:
            if all(len(r)==4 and annual(t,r[3]) and compact(t,r[0])=='수익' for r in g[4:]) and any(re.search('매출액|서비스|로열티',compact(t,r[1])) for r in g[4:]):
                add(t,'대체 후보','서비스·매출유형 후보',[line_node(t,r[1],[r[3]]) for r in g[4:]])
        if len(g[0])==8 and [compact(t,g[0][j]) for j in (3,5,7)]==['고객과의계약에서생기는수익','기타원천으로부터의수익','합계']:
            r=g[-1]
            if len(r)!=8 or not all(annual(t,r[j]) for j in (3,5,7)):continue
            if number(t,r[3])+number(t,r[5])!=number(t,r[7]):continue
            for seg,roots,adj in extra:
                if adj or len(roots)<2 or not any('보고부문' in compact(seg,k) for row in seg.grid[:3] for k in row):continue
                if sum(z['krw'] for z in roots)==number(t,r[3]) and len(set(z['name'] for z in roots))==len(roots):
                    add(seg,'부문별 검산',f'고객계약 수익 · T{t.number} 기타원천 수익 미배분',roots,[line_node(t,g[0][5],[r[5]])])
    return sorted(out,key=lambda p:p['status']!='부문별 검산')
