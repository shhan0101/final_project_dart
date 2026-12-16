"""Offline audit: fixed, receipt-specific XML review and optional unedited paid choices."""
from consolidated_agent50 import *
from semantic_check import relation
from grade_tree import close
from summarize import estimate
import csv,sqlite3
from contextlib import closing
from collections import Counter
def readcsv(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def match(roots,refs,text):
    if not roots:return '비교 보류',0,False
    opts=[[i for i,(label,amt) in enumerate(refs) if relation(r['name'],label,text)] for r in roots]
    pairs=[(j,row[0]) for j,row in enumerate(opts) if len(row)==1 and sum(row[0] in q for q in opts)==1]
    hits=sum(close(roots[j]['krw'],refs[i][1]) for j,i in pairs)
    numeric=len(roots)==len(refs) and all(close(v,w) for v,w in zip(sorted(r['krw'] for r in roots),sorted(w for k,w in refs)))
    return ('전 행 일치' if hits==len(roots)==len(refs) else '금액 차이 포함' if hits<len(pairs) else '분류·명칭 차이'),hits,numeric
def evaluate():
    data=load(OUT/'evidence.json');audit=load(OUT/'manual_review.json')
    base=OUT.parent/'segment_only50'
    old={x['code']:x for x in readcsv(base/'coverage.csv')}
    labels=defaultdict(list);ref=defaultdict(list);totals={}
    for r in readcsv(base/'segments.csv'):
        if r['adjustment']=='0':labels[r['code']].append(dict(name=r['name'],krw=int(r['krw'])))
    for x in readcsv(OUT.parent/'parent_only/comparison.csv'):
        code=x['종목코드'];totals[code]=int(x['에픽 총액(원)']) if x['에픽 총액(원)'] else None
        if x['에픽 사업부'] and x['에픽 매출(원)']:ref[code].append((x['에픽 사업부'],int(x['에픽 매출(원)'])))
    coverage=[];facts=[];compare=[];usage=[];ai=[]
    for d in data:
        code=d['code'];name=d['name'];n=d['receipt'];prefix=[code,name,n]
        assert old[code]['receipt']==n and audit[n]['hash']==sha(dump(d).encode())
        k=audit[n]['choice'];p=d['plans'][int(k)-1] if k.isdigit() else None
        status=p['zone'] if p else {'P':'품목표만 확인','S':'단일부문','E':'법인명 기준 제외'}[k]
        notes=d['single'][0] if k=='S' else (p['title'] if p else d['plans'][-1]['title'])
        basis='';roots=[];adj=[];idx=None;delta=None
        if p:
            roots=p['roots'];adj=[r for r in p['adj'] if r['krw']]
            idx=p['table'];delta=sum(z['krw'] for z in roots+adj)-d['total']
            assert check(roots,adj,d['total']) and delta==p['diff'] and len(roots)>1
            basis='조정 별도' if adj else '직접 합산'
            for role,items in [('사업부',roots),('조정',adj)]:
                for z in items:facts.append(prefix+[status,role,z['name'],z['krw'],','.join(z['cells']),basis])
        text=load(OUT.parent/'tree50_repeat01'/(code+'.input.json'))['text']
        prev=match(labels[code],ref[code],text);cur=match(roots,ref[code],text)
        coverage.append(prefix+[old[code]['status'],status,d['total'],'T%s:%s'%tuple(d['source']),idx,basis,len(roots),sum(z['krw'] for z in adj),delta,notes])
        compare.append(prefix+[totals[code],close(d['total'],totals[code]),len(ref[code]),*prev,*cur,' / '.join(z['name'] for z in roots),' / '.join(a for a,b in ref[code])])
        file=OUT/(code+'.response.json')
        if file.exists():
            r=load(file);assert r['digest']==fingerprint(d)
            a=r.get('answer',{});j=a.get('plan',0)
            sel=d['plans'][j-1] if a.get('kind')=='division' and 1<=j<=len(d['plans']) else None
            if r.get('usage'):usage.append(r['usage'])
            ai.append(prefix+[a.get('kind'),j,sel['table'] if sel else None,a.get('reason'),status,idx,
                    (sel['roots']==roots if sel else {'S':'single','P':'product','E':'entity'}.get(k,'')==a.get('kind'))])
    assert len(coverage)==len({x[0] for x in coverage})==50
    stats=dict(status=dict(Counter(x[4] for x in coverage)),basis=dict(Counter(x[8] for x in coverage if x[8])),
        rows=sum(x[4]=='사업부' for x in facts),old=dict(Counter(x[6] for x in compare)),new=dict(Counter(x[9] for x in compare)),
        total_match=sum(x[4] for x in compare),old_hits=sum(x[7] for x in compare),new_hits=sum(x[10] for x in compare),
        old_money=sum(x[8] for x in compare),new_money=sum(x[11] for x in compare),reference_rows=sum(x[5] for x in compare),
        ai=dict(Counter(x[3] for x in ai)),ai_same=sum(x[-1] for x in ai),calls=len(usage),estimated_usd=float(sum(map(estimate,usage))))
    with closing(sqlite3.connect(OUT/'audit.sqlite')) as db,db:
        for table,cols,rows in [
            ('coverage','code,company,receipt,standalone_status,consolidated_status,revenue_krw,source,division_table,basis,division_count,adjustment_krw,delta_krw,evidence',coverage),
            ('segments','code,company,receipt,scope,role,label,amount_krw,cells,basis',facts),
            ('comparison','code,company,receipt,epic_total,close_total,reference_rows,previous,previous_hits,previous_money,current_status,current_hits,current_money,division_labels,epic_labels',compare),
            ('agent','code,company,receipt,ai_kind,plan,ai_table,reason,reviewed_status,reviewed_table,identical',ai)]:
            with (OUT/(table+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.writer(f);w.writerow(cols.split(','));w.writerows(rows)
            db.execute(f'DROP TABLE IF EXISTS {table}')
            db.execute(f'CREATE TABLE {table}({cols})')
            db.executemany(f"INSERT INTO {table} VALUES({','.join('?' for _ in cols.split(','))})",rows)
    print(stats);save(OUT/'summary.json',stats)
if __name__=='__main__':evaluate()
