from sales_paths import *
from verify_selected import value
from table_search50 import SCALES
from collections import defaultdict
from code765_key import verify
w=root/sys.argv[1]
man=verify(w)
def load(file):
    with (w/file).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
cs=load('companies.csv')
rs=defaultdict(list)
for d in load('paths/sales.csv'):rs[d['코드']].append(d)
counts=Counter();flags=[];per=[]
for v in cs:
 c=v['코드'];p=c+'.json';src=read(w/'output'/p)
 if not src['rows']:continue
 a=read(w/'paths/output'/p);tables=source_tables(src)
 assert len(src['rows'])==len(a['rows'])==len(rs[c])
 nonzero=[];issues=[]
 for i,(row,r,d) in enumerate(zip(src['rows'],a['rows'],rs[c])):
    assert all(row[k]==r[k] for k in row)
    b=tables[r['table']];t=b['cells'];k=r['value']
    assert d['표시명']==r['display_name'] and int(d['금액원'])==r['krw']
    counts['rows']+=1
    try:
        amount=value(t[k])*SCALES[a['unit']]
        if r.get('sign'):amount=-amount
        ok=amount==r['krw']
    except Exception:ok=False
    counts['amount_ok']+=ok
    label=True
    for f,labels in r['dimensions'].items():
        for l in labels:
            counts['components']+=1
            if t.get(l['cell'])!=l['text']:label=False
        if d[f]!=' / '.join(i['text'] for i in labels):label=False
    if not any(r['dimensions'].values()):label=t.get(r['label'])==r['name']
    counts['label_ok']+=label
    if not ok or not label:
        issues.append(k)
        flags.append([v['기업'],r['table'],k,t[k][:65],r['krw'],ok,label])
    if r['krw'] and not d['조정']:nonzero.append(d)
 dif=v['합계판정']=='합계 일치' and v['행비교']=='행 수 다름'
 old=len(set(flat(d['원래명칭']) for d in nonzero))
 new=len(set(flat(d['표시명']) for d in nonzero))
 if dif:
    counts['single_raw']+=len(rs[c])==1
    counts['one_positive_or_negative']+=len(nonzero)<=1
    counts['one_name']+=new<=1
    if new<=1:print('single',v['기업'],old,new)
    counts['one_old']+=old<=1
 per.append(dict(기업=v['기업'],코드=c,합계판정=v['합계판정'],행비교=v['행비교'],원본행수=len(rs[c]),조정및0원제외행수=len(nonzero),기존명칭수=old,새명칭수=new,원문대사검토셀=' '.join(issues),표시명=' | '.join(i['표시명'] for i in rs[c])))
print(counts);print(flags[:8])
with (w/'paths/quality.csv').open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=list(per[0]));writer.writeheader();writer.writerows(per)
save(w/'paths/quality.json',dict(counts=counts,flags=flags))
