"""Read-only evidence for 2026 Q3 standalone revenue. No benchmark input."""
from parent_only import scan,extras,more,DEST,c,compact,check
import re,json,time,sys,csv
from collections import Counter
RUN=DEST.parent/'tool50'
RUN.mkdir(exist_ok=True)
def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8')
def load(path):
    return json.loads(path.read_text(encoding='utf8'))

def sections(raw):
    for key in ['2','4','1']:
        m=re.search('AASSOCNOTE="L-0-2-'+key+'-L1"',raw)
        if m:
            chunk=raw[m.end():m.end()+50000].split('<TITLE ')[0]
            s=c.clean(chunk.split('>',1)[-1])
            yield key,s[:210],re.findall(r'.{0,35}(?:별도기준|별도재무제표|별도 기준|연결기준|연결 기준).{0,40}',s)[:2]

def vertical(raw,target):
    from parent_more import annual,balanced,line_node,number
    start=raw.index('AASSOCNOTE="D-0-3-5-0"')
    end=raw.index('AASSOCNOTE="D-0-3-6-0"',start)
    for m in re.finditer(r'<TABLE .*?</TABLE>',raw[start:end],re.S):
        if 'SeparateMember' not in m[0] or '누적' not in m[0] or 'ifrs-full_Revenue' not in m[0]:continue
        at=start+m.start()
        t=c.table(raw.count('<TABLE ',0,at)+1,m[0],raw[at-1200:at])
        g=t.grid
        if not t.scale or len(g)<5 or not all(len(r)==3 for r in g):continue
        if not any(compact(t,r[-1])=='누적' for r in g[:3]):continue
        if not annual(t,g[-1][-1]) or abs(number(t,g[-1][-1])-target)>t.scale:continue
        rows=[r for r in g[:-1] if annual(t,r[-1])]
        if len(rows)<2 or not all(re.search('매출|수익|판매|임대|배당',compact(t,r[0])) for r in rows):continue
        roots=[line_node(t,r[0],[r[-1]]) for r in rows]
        if balanced(t,roots,target):
            yield dict(table=t.number,status='대체 후보',reason='별도 수익유형 누적 '+t.preceding[-100:],roots=roots,adj=[])

def extract(x,ts,txt,raw):
    target=x['target']
    single=re.search(r'.{0,25}(?:단일(?:의)?|하나의|1개의?)\s*(?:영업|보고|사업)?부문.{0,55}',txt)
    plans=[];extra=[];seen=set()
    if target:
        for t in ts.values():
            for roots,adj in extras(t):
                extra.append((t,roots,adj))
                if check(roots,adj,target) and abs(sum(z['krw'] for z in roots+adj)-target)<=t.scale*(len(roots)+len(adj)+1):
                    x['plans'].append(dict(table=t.number,roots=roots,adj=adj))
        for p in x['plans']+more(x,ts,raw,extra)+list(vertical(raw,target)):
            r,a=p['roots'],p['adj']
            if not check(r,a,target) or len(r)<2:continue
            t=ts.get(p['table'])
            headers=[];context=p.get('reason','')
            official=p.get('status')=='부문별 검산'
            if t:
                headers=[' '.join(dict.fromkeys(compact(t,k) for k in row))[:160] for row in t.grid[:3]]
                context+=' '+t.preceding[-175:]
                if 'status' not in p:
                    official=bool('부문' in t.preceding or any('SegmentsAxis' in b.get('ACONTEXT','') for b in t.attrs.values()) or any('사업부' in z['name'] for z in r))
                    h=' '.join(headers)
                    if re.search('제품별|품목별|상품별',t.preceding) or ('제품과용역' in h and '보고부문' not in h):official=False
            sig=str([(z['name'],z['cells']) for z in r+a])
            if sig in seen:continue
            seen.add(sig)
            plans.append(dict(table=p['table'],roots=r,adj=a,eligible=official,context=context,headers=headers,delta=sum(z['krw'] for z in r+a)-target))
    return dict(code=x['code'],name=x['name'],receipt=x['receipt'],total=target,source=x['statement'][:2] if target else None,
        single=single.group() if single else '',notes=re.findall(r'.{0,30}(?:영업부문|보고부문|사업부문).{0,65}',txt)[:5],
        body=list(sections(raw)),plans=plans)

def prepare():
    start=time.monotonic();data=[]
    for args in scan():
        d=extract(*args);data.append(d)
        print(d['name'],len(d['plans']),len(d['body']),flush=True)
    assert len(set(x['code'] for x in data))==len(data)==50
    save(RUN/'data.json',data)
    save(RUN/'local.json',dict(seconds=time.monotonic()-start))
if __name__=='__main__' and sys.argv[1]=='prepare':prepare()
