"""Read only frozen answers. Numeric and source checks are common to both arms."""
from split50 import *
from collections import Counter,defaultdict
from contextlib import closing
from summarize import estimate
from grade_tree import close
import csv,sqlite3
import copy
from statistics import median
GENERIC=re.compile(r'^(?:제품과용역|제품및서비스|상품|제품|제품매출액?|상품매출액?|용역|재화|서비스|합계|소계|총계|수익|매출액|기타수익|재화의판매|용역의제공|기타매출액?)$')
def locs(t,k):
    return {(i,j) for i,row in enumerate(t.grid) for j,v in enumerate(row) if k==v}
def aligned(t,keys,others):
    return any(x==p or y==q for k in keys for x,y in locs(t,k) for m in others for p,q in locs(t,m))
def monetary_table(t,refs):
    if t.scale or not refs or len(t.grid)<3:return t
    unit=re.search(r'단위[:：][^)]{1,35},(백만원|천원|억원|원)\)',c.compact(t.preceding))
    if not unit:return t
    cols=[j for j,k in enumerate(t.grid[1]) if c.compact(t.cells.get(k,''))=='금액']
    if not cols or not all(any(r>1 and j==cols[0] for r,j in locs(t,v.split(':')[-1])) for v in refs):return t
    t=copy.copy(t);t.scale=c.UNITS[unit[1]]
    return t
def stem(s):return re.sub(r'(사업부문|사업부|부문)$','',c.compact(s))
def find(f,t,name,exact=False):
    s=c.compact(name)
    return [k for k,v in t.cells.items() if s and (t.number,k) in f.shown and
            (s==c.compact(v) if exact else s in c.compact(v))]
def product(f,g,parents,segments):
    label=g['label'].strip();key=c.compact(label);n=g['table']
    ids={int(m[1]) for ref in g['cells'] if (m:=re.fullmatch(r'T(\d+):R\d+C\d+',ref))}
    if n not in f.opened and len(ids)==1:n=next(iter(ids))
    if n not in f.opened:raise ValueError('표 미제공')
    t=monetary_table(f.table(n),g['cells']);names=find(f,t,label,True) or find(f,t,label)
    residual=key=='기타매출' and '제품별' in t.preceding
    if not names or (GENERIC.fullmatch(key) and not residual) or key in parents or re.match('배당금|배당수익',key):raise ValueError('명칭·유형 검토')
    zone=f.idx[n-1][3]
    i,j=f.idx[n-1][:2]
    context=c.compact(t.preceding[-105:]+c.clean(f.s[j:j+700])[:110])
    company=re.sub(r'주식회사|㈜|\(주\)','',c.compact(f.d['name']))
    corp=[k for k,v in t.cells.items() if re.sub(r'주식회사|㈜|\(주\)','',c.compact(v))==company]
    local=any(set(t.grid[r]).intersection(corp) for k in names for r,_ in locs(t,k))
    if zone=='본문' and not local and '별도' not in context and '연결' in context:raise ValueError('연결 본문')
    parent=c.compact(g['parent'])
    refs=list(g['cells'])
    # A merged type cell shifts the physical amount column on continuation rows.
    headers=[j for j,k in enumerate(t.grid[0]) if c.compact(t.cells.get(k,'')) in ('매출액','금액')]
    if len(headers)==1 and '별도' in context and len(refs)<=1:
        hits=[]
        for r in t.grid[1:]:
            if headers[0]>=len(r) or not set(names).intersection(r):continue
            cell=r[headers[0]]
            if (n,cell) not in f.shown or number(t,cell) is None:continue
            rowtext=' '.join(c.compact(t.cells.get(k,'')) for k in r)
            keys=[p for p in parents if len(stem(p))>=2 and stem(p) in rowtext]
            if len(keys)==1 and (not parent or parent==keys[0]):hits.append((r,cell,keys[0]))
            elif len(names)==1:hits.append((r,cell,''))
        if len(hits)==1:
            row,cell,anchor=hits[0]
            names=[k for k in names if k in row]
            refs=[f'T{n}:{cell}']
        else:anchor=''
    else:anchor=''
    link=parents[parent]['name'] if parent in parents and aligned(t,names,find(f,t,g['parent'],True)) else ''
    if anchor:link=parents[anchor]['name']
    if not link and parent and len(stem(parent))>=2:
        candidates=[p for p in parents if stem(p)==stem(parent)]
        if len(candidates)==1 and aligned(t,names,find(f,t,g['parent'],True)):
            link=parents[candidates[0]]['name']
    details=[s for s in dict.fromkeys(g['details']) if c.compact(s)!=key and aligned(t,names,find(f,t,s))]
    out=dict(label=label,table=n,label_cell=names[0],parent=link,details=details,cells=[],amount=None,scale=t.scale,status='명칭 후보')
    for ref in refs:
        m=re.fullmatch(r'T(\d+):(R\d+C\d+)',ref.strip('* '))
        if not m or int(m[1])!=n or (n,m[2]) not in f.shown or not t.scale:raise ValueError('셀·단위 오류')
        k=m[2];ctx=t.attrs.get(k,{}).get('ACONTEXT','')
        if ctx and not (ctx.startswith('CFY2026dTQA_') and 'SeparateMember' in ctx):raise ValueError('기간·범위 오류')
        if not aligned(t,names,[k]) or number(t,k) is None:raise ValueError('금액과 명칭 위치')
        if ref in segments:raise ValueError('사업부 금액 재사용')
        out['cells'].append(f'T{n}:{k}')
        out['amount']=(out['amount'] or 0)+number(t,k)
    if out['cells']:
        out['status']='미검산'
        if zone=='본문' and not local and '별도' not in context:out['status']='범위 검토'
    return out
def grade(f,b,p):
    parents={c.compact(v['name']):v for v in b['facts'] if not v['adj']}
    segments={ref for v in b['facts'] for ref in v['cells']}
    groups=[];errors=[];seen=set()
    for g in p.get('groups',[]):
        try:
            v=product(f,g,parents,segments)
            k=(v['parent'],c.compact(v['label']))
            if k in seen:raise ValueError('중복 항목')
            groups.append(v);seen.add(k)
        except ValueError as e:errors.append(g['label']+' '+str(e))
    sets=defaultdict(list)
    for v in groups:
        if v['status']=='미검산':sets[v['table']].append(v)
    for rows in sets.values():
        refs=[r for v in rows for r in v['cells']]
        if len(refs)!=len(set(refs)):continue
        def ok(vs,target):
            s=sum(v['amount'] for v in vs)
            return close(s,target) and abs(s-target)<=vs[0]['scale']*(1+sum(len(v['cells']) for v in vs))
        if ok(rows,f.target):
            for v in rows:v['status']='전사 검산'
        for k,z in parents.items():
            sub=[v for v in rows if c.compact(v['parent'])==k]
            if sub and ok(sub,z['krw']):
                for v in sub:v['status']='사업부 검산'
    for v in groups:
        if v['status']=='전사 검산':v['parent']=''
    return groups,errors
def checked(v):return v['status'] in ('사업부 검산','전사 검산')
def export(db,name,cols,rows):
    db.execute(f'DROP TABLE IF EXISTS {name}')
    db.execute(f'CREATE TABLE {name}({cols})')
    db.executemany(f"INSERT INTO {name} VALUES({','.join('?' for _ in cols.split(','))})",rows)
    with (OUT/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(cols.split(','));w.writerows(rows)
def score():
    rows=[];nodes=[];summary={};costs=defaultdict(list);comp=[];examples=[]
    with (OUT.parent/'parent_only/comparison.csv').open(encoding='utf-8-sig') as f:
        refs=defaultdict(list);basis={}
        for x in csv.DictReader(f):
            code=x['종목코드'];basis[code]=x['전사 매출 비교']
            if x['에픽 사업부'] and x['에픽 매출(원)']:refs[code].append((x['에픽 사업부'],int(x['에픽 매출(원)'])))
    for d in sample():
        code=d['code'];f=Filing(code);evidence(f)
        logs={m:load(path(code,m)) for m in ['combined','segment','product']}
        for mode,r in logs.items():costs[mode].append(r)
        combined=logs['combined'].get('answer',{})
        line=[code,d['name']]
        for arm,s,p in [('combined',combined.get('business',{}),combined.get('products',{})),('split',logs['segment'].get('answer',{}),logs['product'].get('answer',{}))]:
            b=business(f,s)
            if f.singles and b['kind']=='review':b=dict(kind='single',facts=[],reason='별도주석 '+f.singles[0])
            if b['kind']=='segment' and any('제품별' in f.table(int(ref[1:].split(':')[0])).preceding for v in b['facts'] for ref in v['cells']):
                b=dict(kind='review',facts=[],reason='제품별 표이므로 사업부 제외')
            if b['kind']=='parent' and any(re.sub(r'주식회사|㈜|\(주\)','',c.compact(v['name']))==c.compact(d['name']) for v in b['facts']):
                b=dict(kind='review',facts=[],reason='법인명을 사업부로 선택')
            gs,err=grade(f,b,p)
            roots=[v for v in b['facts'] if not v['adj']]
            money=[v for v in gs if checked(v)]
            links=[v for v in money if v['status']=='사업부 검산']
            prefix=[code,d['name'],d['receipt'],arm]
            nodes.append(prefix+['total','','전체 매출',f.target,str(f.d['source']),'별도 누적'])
            for v in b['facts']:nodes.append(prefix+['adjust' if v['adj'] else b['kind'],'전체 매출',v['name'],v['krw'],','.join(v['cells']),'전사 검산'])
            for v in gs:
                addr=f"T{v['table']}:{v['label_cell']}"
                nodes.append(prefix+['product',v['parent'],v['label'],v['amount'] if checked(v) else None,','.join(v['cells']) or addr,v['status']])
                for name in v['details']:nodes.append(prefix+['detail',v['label'],name,None,'T'+str(v['table']),'명칭 후보'])
            q=refs[code]
            matched=sum(any(c.compact(label)==c.compact(v['name']) and close(amount,v['krw']) for v in roots) for label,amount in q)
            metrics=[b['kind'],len(roots),len(gs),len(money),len(links),sum(len(v['details']) for v in gs)]
            rows.append(prefix+metrics+[basis[code],len(q),matched,b['reason'],p.get('reason',''),' / '.join(err)])
            line+=metrics[:5]
        comp.append(line)
    for arm in ('combined','split'):
        a=[v for v in rows if v[3]==arm]
        summary[arm]=dict(kinds=dict(Counter(v[4] for v in a)),counts=[sum(v[i] for v in a) for i in range(5,10)],
            companies=[sum(bool(v[i]) for v in a) for i in range(5,10)],epic_matches=sum(v[12] for v in a))
    for mode,rs in costs.items():
        summary[mode+'_usage']=dict(calls=len(rs),success=sum('answer' in r for r in rs),usd_est=sum(float(estimate(r['usage'])) for r in rs if 'usage' in r),
           tokens=sum(r['usage']['total_tokens'] for r in rs if 'usage' in r),median_seconds=median(r['seconds'] for r in rs))
    assert len(list(OUT.glob('*.started')))==150 and len(rows)==100
    with closing(sqlite3.connect(OUT/'results.sqlite')) as db,db:
        export(db,'coverage','code,company,receipt,arm,kind,segments,products,verified_products,verified_links,details,epic_scope,epic_rows,epic_exact,business_reason,product_reason,exceptions',rows)
        export(db,'nodes','code,company,receipt,arm,level_type,parent,label,krw,source,status',nodes)
        export(db,'comparison','code,company,combined_kind,combined_business_rows,combined_products,combined_amounts,combined_links,split_kind,split_business_rows,split_products,split_amounts,split_links',comp)
    save(OUT/'summary.json',summary);print(summary)
if __name__=='__main__':score()
