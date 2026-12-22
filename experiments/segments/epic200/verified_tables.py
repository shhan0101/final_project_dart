"""2026Q3. DART-only whole-table candidates. No previous model choices or benchmark rows."""
from collections import Counter,defaultdict
from pathlib import Path
import re,sys,json,os
from semantic_check import tables,read
from tree50 import c,load,ROOT,D,sha,num,dump
from filing_first import addr,number,compact,vertical,horizontal,node,TOTAL
from grade_tree import close

DEST=D.parent/'verified50'
ADJ=r'내부거래|연결조정|조정및제거|부문간제거|조정사항|조정및상계|연결제거|조정/제거|조정및기타|제거및조정|조정및소거|조정과제거'
GENERIC=r'^(전체|부문|보고부문|영업부문|계속영업|구분|당분기|누적|3개월|공시금액|제품과용역|사업부문|기업전체|부문의합계|고객과의계약에서생기는수익|수익|매출액|매출|영업수익|사업|부문정보|공시된금액)$'
def useful(s):
    return (bool(s) and not re.search(GENERIC,s) and not re.search('합계|당분기|[0-9]개월|수익인식|부문별|재화나용역의이전|한시점에|기간에걸쳐|주요제품|매출액및기타수익',s)
            and 1<len(s)<64 and re.search('[가-힣A-Za-z]',s))
def tagged(t,k,member='ConsolidatedMember'):
    a=t.attrs.get(k,{})
    ctx=a.get('ACONTEXT','')
    return (ctx.startswith('CFY2026dTQA_') and member in ctx and
        a.get('ACODE') in ('ifrs-full_Revenue','ifrs-full_RevenueFromContractsWithCustomers','dart_OperatingRevenue')
        and ('ADECIMAL' not in a or int(a['ADECIMAL'])==1-len(str(t.scale))))

def line_node(t,label,keys,children=None):
    z=node(t.cells[label].strip(),sum(number(t,k) for k in keys),[addr(t,k) for k in keys],children)
    z['label_cell']=addr(t,label)
    return z

def check(roots,bridges,target):
    items=roots+bridges
    ids=[k for z in items for k in z['cells']]
    return (bool(roots) and len(ids)==len(set(ids)) and len(roots)==len({c.compact(z['name']) for z in roots})
        and all(c.compact(z['name']) not in TOTAL|{''} and z['krw']>=0 for z in roots)
        and close(sum(z['krw'] for z in items),target))

def matrix(t,target,member='ConsolidatedMember'):
    for y,row in enumerate(t.grid):
        if not y:continue
        cols=[j for j,k in enumerate(row) if tagged(t,k,member) and number(t,k) is not None]
        if len(cols)<2:continue
        if len(set(row[j] for j in cols))!=len(cols):continue
        # Try complete rows at every plausible header depth; no subsets of business lines.
        for h in reversed(t.grid[:y]):
            if len(h)<=max(cols) or compact(t,h[0]):continue
            parts=defaultdict(list);bridges=[];bad=False
            for j in cols:
                k=row[j];v=number(t,k);label=h[j];s=compact(t,label)
                ctx=t.attrs[k]['ACONTEXT']
                if re.search('Geographical|MajorCustomers',ctx):bad=True;break
                if ctx.endswith('_'+member) and close(v,target):continue
                if '합계' in s:
                    if re.search('EliminationOfIntersegment|ReconcilingItems',ctx) and not bridges:
                        label=next((rr[j] for rr in t.grid[:y] if j<len(rr) and re.search(ADJ,compact(t,rr[j]))),label)
                        bridges.append(line_node(t,label,[k]))
                    continue
                if re.search(ADJ,s) or re.search('EliminationOfIntersegment|ReconcilingItems',ctx):
                    bridges.append(line_node(t,label,[k]));continue
                if not useful(s) or re.search('지역|당기|전기|국내$|해외$|내수$|수출$|외부매출|총매출',s):
                    bad=True;break
                parts[label].append(k)
            if bad or len(parts)<2:continue
            roots=[line_node(t,l,ks) for l,ks in parts.items()]
            continued=[z for z in roots if compact_name(z)!='중단영업']
            if len(continued)<len(roots) and abs(sum(z['krw'] for z in continued+bridges)-target)<=t.scale:
                roots=continued
            if check(roots,bridges,target):
                yield roots,bridges,'TAGGED'
                break
        # Each segment can have gross, signed adjustment and net columns.
        if len(cols)>=9 and len(cols)%3==0 and all('연결조정' in compact(t,t.grid[y-1][j]) for j in cols[1::3]):
            for h in reversed(t.grid[:y]):
                if len(h)<=max(cols) or '합계' not in compact(t,h[cols[-1]]):continue
                if not all(h[j]==h[j+1]==h[j+2] and useful(compact(t,h[j])) for j in cols[:-3:3]):continue
                net=horizontal(t,[line_node(t,h[j],[row[j]]) for j in cols[:-3:3]],target)
                if net and check(*net[:2],target):yield net;break

def ordinary(t,target):
    g=t.grid
    for y,row in enumerate(g):
        if y<2 or len(row)<4 or compact(t,row[0]) not in ('외부고객으로부터의수익','외부고객매출액','외부매출액'):continue
        if len(g[0])!=len(row) or len(g[1])!=len(row) or compact(t,g[0][1])!='당분기':continue
        if '합계' not in compact(t,g[1][-1]) or any(number(t,k) is None for k in row[1:]):continue
        if not close(number(t,row[-1]),target):continue
        z=[line_node(t,g[1][j],[row[j]]) for j in range(1,len(row)-1)]
        if check(z,[],target):yield z,[],'EXTERNAL'

def business(t,target):
    g=t.grid
    if len(g)<2 or not g[0] or '고객사' in ''.join(compact(t,line[0]) for line in g if line):return
    if len(g[0])>=3 and len(g[1])>=3:
        a=vertical(t,target)
        if a and check(*a[:2],target):
            if len(a[0])==1 and re.search('종속회사|종속기업',a[0][0]['name']) and len(g)==3:
                q=next((j for j,k in enumerate(g[0]) if compact(t,k)=='품목'),None)
                if q is not None and useful(compact(t,g[1][q])):
                    a[0][0].update(name=t.cells[g[1][q]],label_cell=addr(t,g[1][q]))
            yield a
            return
    # Read current amount column, retaining the physical cell on each line.
    for y,h in enumerate(g[:4]):
        col=next((j for j,k in enumerate(h) if j and re.fullmatch(r'(?:매출액|영업수익|매출|금액|당분기매출액)(?:\(.{0,8}\))?',compact(t,k))),None)
        if col is None and y==0 and compact(t,h[0])=='사업부문' and (len(g)<2 or not any(compact(t,k) in ('매출액','금액') for k in g[1])):
            col=next((j for j,k in enumerate(h) if j and '2026년3분기' in compact(t,k)),None)
        if col is None or not all(len(line)>col for line in g):continue
        period=''.join(compact(t,z[col]) for z in g[:y+1])
        if re.search('전분기|전기말|20(?:2[0-5]|1[0-9])년|3개월',period):continue
        groups=defaultdict(list);bridges=[];total=None;bad=False;subs=[];used=set();pretotal=None
        for line in g[y+1:]:
            k=line[col];lab=line[0];s=compact(t,lab)
            if k in used:continue
            used.add(k)
            if compact(t,k) in ('','-','–'):continue
            if col>=2 and line[1]!=lab and '부문합계' in compact(t,line[1]):continue
            v=number(t,k)
            if v is None:bad=True;break
            if re.search(ADJ,s):
                bridges.append(line_node(t,lab,[k]));continue
            if s=='단순합계' or s.startswith('소계('):
                pretotal=v;continue
            if s in TOTAL or s.startswith('합계(') or re.fullmatch(r'(?:연결)?(?:합계|매출액?|영업수익|매출합계|매출액합계|수익|매출계|총매출액|Total)',s,re.I):
                if close(v,target):total=k
                else:bad=True;break
                continue
            if re.search(r'부문계$|소계$|부문합계|부문합계\(주',s):
                subs.append(line_node(t,lab,[k]));continue
            if any(compact(t,q) in TOTAL for q in line[1:col]):continue
            if not useful(s) or re.search('국내$|해외$|내수$|수출$|지역$|단순합계',s):bad=True;break
            if col>=2 and g[0][0]==g[0][1] and line[0]!=line[1] and compact(t,line[1]).endswith('사업') and not any(compact(t,r[1]) in TOTAL and r[0]==lab for r in g if len(r)>1):
                lab=line[1]
            groups[lab].append((k,line))
        if bad:continue
        roots=[]
        for label,parts in groups.items():
            children=[]
            if len(parts)>1:
                for k,line in parts:
                    q=next((q for q in line[1:col] if q!=label and useful(compact(t,q))),None)
                    if q:children.append(line_node(t,q,[k]))
            roots.append(line_node(t,label,[k for k,_ in parts],children))
        if pretotal and abs(sum(z['krw'] for z in roots)-pretotal)>t.scale*len(roots):continue
        if not total and (len(roots)!=1 or '100' not in ''.join(t.cells[q] for q in g[-1])):continue
        if total and abs(sum(z['krw'] for z in roots+bridges)-number(t,total))>t.scale*(len(roots)+len(bridges)+1):continue
        if subs and (len(roots)!=len(subs) or any(not close(v['krw'],b['krw']) for v,b in zip(roots,subs))):continue
        if check(roots,bridges,target):yield roots,bridges,'BUSINESS'

def compact_name(z):return c.compact(z['name'])

def scan(r,index):
    ix=index[r['receipt']]
    b={x['table']:x for x in ix['business'] if x['section'] in ('제품','매출','개요','영업') and x['sales']}
    n={x['table']:x['title'] for x in ix['facts']}
    raw=(ROOT.parents[1]/'data/legacy_input'/r['receipt']/(r['receipt']+'.xml')).read_text(encoding='utf-8-sig')
    scope,main,other,*_=c.locate(raw,'ifrs-full_Revenue')
    assert scope=='consolidated' and main and int(c.amount(main[2])*main[3])==r['total']
    out=[];seen=set();examined=0
    for t in tables(r,set(b)|set(n)|set(other)):
        if not t.scale or len(t.grid)<2:continue
        examined+=1
        note=t.number not in b
        title=n.get(t.number,'연결 주석') if note else b[t.number]['title']
        for get in ([matrix,ordinary] if note else [business]):
            for roots,adj,method in get(t,r['total']):
                if not check(roots,adj,r['total']):continue
                # An aggregate can pass the percentage threshold despite a missing small line.
                if abs(sum(z['krw'] for z in roots+adj)-r['total'])>t.scale*(1+len(roots)+len(adj)):continue
                if len(roots)==1 and '종속회사' in roots[0]['name'] and len(t.grid)==3:
                    j=next((j for j,k in enumerate(t.grid[0]) if compact(t,k)=='품목'),None)
                    if j is not None and useful(compact(t,t.grid[1][j])):
                        roots[0].update(name=t.cells[t.grid[1][j]],label_cell=addr(t,t.grid[1][j]))
                sig=tuple((c.compact(z['name']),z['krw']) for z in roots)
                if (t.number,sig) in seen:continue
                seen.add((t.number,sig))
                keys=set(k.split(':')[1] for z in roots+adj for k in z['cells'])
                excerpts=[]
                for row in t.grid:
                    if keys.intersection(row):
                        txt=' / '.join(dict.fromkeys(t.cells[k][:95] for k in row if t.cells[k] and num(t.cells[k]) is None and '%' not in t.cells[k]))
                        if txt:excerpts.append(txt[:210])
                # Retain the exact evidence and header information of the accepted table only.
                out.append(dict(table=t.number,method=method,title=title,roots=roots,bridges=adj,excerpt=excerpts[:40],scale=t.scale))
    return dict(code=r['code'],name=r['name'],receipt=r['receipt'],target=r['total'],examined=examined,plans=out)

def build():
    ix={x['receipt']:x for x in load(D.parent/'structure/index.json')}
    DEST.mkdir(exist_ok=True)
    data=[scan(r,ix) for r in load(D/'sample.json')]
    payload=json.dumps(data,ensure_ascii=False,indent=1)
    dest=DEST/'candidates.json'
    if any(DEST.glob('*.started')) and dest.read_text(encoding='utf8')!=payload:raise ValueError('start a new snapshot')
    dest.write_text(payload,encoding='utf8')
    for i,x in enumerate(data):print(i,x['name'],' '.join(str(z['table'])+':'+','.join(v['name'][:10] for v in z['roots'][:4]) for z in x['plans'])[:140])
if __name__=='__main__':build()
