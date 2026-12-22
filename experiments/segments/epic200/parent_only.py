from verified_tables import *
import json
def scan():
    reports={r['receipt']:r for r in read(ROOT/'results/2026Q3/reports.csv')}
    for x in load(DEST/'filing_first/filings.json'):
        n=x['receipt']
        b=(ROOT.parents[1]/'data/legacy_input'/n/(n+'.xml')).read_bytes()
        if sha(b)!=reports[n]['sha256']:raise ValueError(n)
        raw=b.decode('utf-8-sig')
        scope,m,ts,txt=c.locate(raw,'ifrs-full_Revenue',separate_only=True)
        target=int(c.amount(m[2])*m[3]) if m else None
        plans=[]
        if target:
            for t in ts.values():
                for roots,adj,method in [*matrix(t,target,'SeparateMember'),*ordinary(t,target)]:
                    if abs(sum(z['krw'] for z in roots+adj)-target)>t.scale*(len(roots)+len(adj)+1):continue
                    plans.append(dict(table=t.number,roots=roots,adj=adj,method=method))
        yield dict(code=x['code'],name=x['name'],receipt=n,target=target,statement=m,plans=plans),ts,txt,raw

from verified_tables import tagged,line_node
import sqlite3,csv
from contextlib import closing
from parent_more import more

def extras(t):
    g=t.grid
    for y,row in enumerate(g):
        if y<2:continue
        if y>=3 and compact(t,row[0])=='순매출액' and '영업부문' in t.preceding and '당분기' in t.preceding and '합계' in compact(t,g[y-3][-1]) and compact(t,g[y-3][0])=='':
            yield [line_node(t,g[y-3][j],[row[j]]) for j in range(1,len(row)-1)],[]
        if not any(tagged(t,k,'SeparateMember') for k in row):continue
        for h in g[:y]:
            if len(h)!=len(row):continue
            parts=[];adj=[]
            for j,k in enumerate(row):
                if not tagged(t,k,'SeparateMember'):continue
                ctx=t.attrs[k]['ACONTEXT']
                if 'UnallocatedAmountsMember' in ctx:
                    l=next((r[j] for r in g[:y] if '미배분' in compact(t,r[j])),None)
                    if l:adj.append(line_node(t,l,[k]))
                elif 'SegmentsAxis' in ctx and '합계' not in compact(t,h[j]) and compact(t,h[j]) and not ctx.endswith('OperatingSegmentsMember'):
                    parts.append(line_node(t,h[j],[k]))
            if adj and len(parts)>=2:yield parts,adj
            if any('보고부문' in compact(t,k) for r in g[:y] for k in r):
                ids=[j for j,k in enumerate(row) if tagged(t,k,'SeparateMember') and '제품과용역합계' in compact(t,g[y-2][j])]
                if len(ids)>1 and len(set(h[j] for j in ids))==len(ids) and all(compact(t,h[j]) not in ('누적','3개월') for j in ids):
                    yield [line_node(t,h[j],[row[j]]) for j in ids],[]
    if len(g)>3 and any(compact(t,k)=='수익' for k in g[0]) and '합계' in ''.join(compact(t,k) for k in g[-1][:2]):
        z=[]
        for row in g[2:-1]:
            for k in row:
                if tagged(t,k,'SeparateMember') and 'SegmentsAxis' in t.attrs[k]['ACONTEXT'] and len(row)>1:
                    z.append(line_node(t,row[1],[k]))
        if len(z)>1:yield z,[]

def run():
    base=DEST.parent/'parent_only';base.mkdir(exist_ok=True)
    out=[];facts=[];fallback=[];adjustments=[]
    for x,ts,txt,raw in scan():
        target=x['target'];code=x['code']
        single=re.search(r'.{0,15}(?:단일(?:의)?|하나의|1개의?)\s*(?:영업|보고|사업)?부문.{0,28}',txt)
        checks=[];extra=[]
        if target and not single:
            for t in ts.values():
                for roots,adj in extras(t):
                    extra.append((t,roots,adj))
                    if check(roots,adj,target) and abs(sum(z['krw'] for z in roots+adj)-target)<=t.scale*(len(roots)+len(adj)+1):
                        x['plans'].append(dict(table=t.number,roots=roots,adj=adj))
            for p in x['plans']:
                t=ts[p['table']]
                if re.search('제품별|품목별|상품별',t.preceding):continue
                if any('제품과용역' in compact(t,k) for r in t.grid[:5] for k in r) and not any('보고부문' in compact(t,k) for r in t.grid[:5] for k in r):continue
                if not ('부문' in t.preceding or any('SegmentsAxis' in a.get('ACONTEXT','') for a in t.attrs.values()) or any('사업부' in z['name'] for z in p['roots'])):continue
                checks.append(p)
            if not checks:checks=more(x,ts,raw,extra)
        status='미확정';memo=''
        if single:
            status='단일부문';memo=single.group()
        elif checks:
            p=checks[0];status=p.get('status','부문별 검산');memo=('T'+str(p['table'])+' '+p.get('reason','')).strip()
            for z in p['roots']:
                (fallback if status=='대체 후보' else facts).append((code,x['name'],z['name'],z['krw'],x['receipt'],','.join(z['cells'])))
            for z in p['adj']:
                adjustments.append((code,x['name'],z['name'],z['krw'],x['receipt'],','.join(z['cells'])))
            if p['adj']:memo+=' / 조정·미배분 '+str(sum(z['krw'] for z in p['adj']))+'원'
        elif re.search('영업부문과 관련된 공시사항을.{0,9}연결재무제표',txt):memo='연결 주석 참조'
        out.append((code,x['name'],status,target,x['receipt'],('T%s:%s'%tuple(x['statement'][:2])) if target else '',memo))
        print(x['name'],status,memo,[z['name'] for z in checks[0]['roots']] if checks else [],flush=True)
    if len(out)!=50:raise ValueError(len(out))
    with closing(sqlite3.connect(base/'parent.sqlite')) as db,db:
        spec='code,company,segment,revenue_krw,receipt,cells'
        for name,cols,rows in [('segments',spec,facts),('alternatives',spec,fallback),('adjustments',spec,adjustments),('coverage','code,company,status,total_krw,receipt,source,note',out)]:
            db.execute(f'CREATE TABLE IF NOT EXISTS {name}({cols})')
            db.execute(f'DELETE FROM {name}')
            db.executemany(f"INSERT INTO {name} VALUES({','.join('?' for _ in cols.split(','))})",rows)
            with (base/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(cols.split(','));w.writerows(rows)
if __name__=='__main__':run()

