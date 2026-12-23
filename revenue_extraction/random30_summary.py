"""DART-only display projections. No changes to the agent's selected table."""
import sys
from all_table_candidates import guard,Table,Grid,SCALES,flat
if __name__=='__main__':
    sys.addaudithook(guard)
from random30 import save
import re
from decimal import Decimal
from random30 import DEST, pinned, prepare
S='4b2784a936ee1b1bb32daa01bfaa8a59dd9bc1f739bf00b24b57b3255af4bf1f'
H='1b9add03a7a6e80fb817454a3a5784fc1ce06fd03295e4803f6c908d25eafc53'
root=DEST/('sample-'+S)
run=pinned(root/f'frozen-{H}.json',H)
file=root/run['packets']
packets=pinned(file,file.stem.split('-')[-1])
rs=run['results']
previous={r['code']:r for r in rs}
if '--bounded' in sys.argv:
    root=root/'bounded-v2'
    H='d05e4380b805cdec4883d62ac46365ec16c6e660b5a234d2f65bc1a06ac3a789'
    run=pinned(root/f'reviewed-{H}.json',H)
    assert run['packets']==file.name
    rs=run['results']
    assert len(rs)==30 and set(previous)=={r['code'] for r in rs}


def amount(s, unit):
    s=flat(s).replace(',','').removesuffix(unit)
    s=re.sub(r'\([\d.]+%\)$','',s)
    if re.fullmatch(r'-?\d+(?:\.\d+)?',s):
        return int(Decimal(s)*SCALES[unit])
    if re.fullmatch(r'\(\d+\)',s):
        return -int(s[1:-1])*SCALES[unit]


def projection(raw,unit,total):
    t=Table(0,raw,'','','')
    g=Grid(t)
    hits=[(y,x) for y in g.rows for x in g.cols
          if (n:=amount(g.val(g.at(y,x)),unit)) is not None and abs(n-total)*2<=SCALES[unit]]
    if len(hits)!=1:
        return []
    end,x=hits[0]
    rows=[]
    for y in range(1,end+1):
        key=g.at(y,x)
        n=amount(g.val(key),unit)
        if n is None:
            continue
        labels=[]
        for j in range(1,x):
            k=g.at(y,j)
            v=t.cells.get(k,'').strip()
            if not v or v in labels or v in ('-','–') or amount(v,unit) is not None:
                continue
            if len(v)<65:
                labels.append(v)
        rows.append([' / '.join(labels),n,key])
    return rows


def summaries(r,packet):
    public,private=prepare(packet)
    tid,raw,items=private[r['number']]
    assert (r['table'],r['raw'])==(tid,raw)
    if not r['checked']:
        units=items[0]['units']
        return [['누적 열 원문 · 소계 포함, 합산 금지', projection(raw,units[0],r['total']) if len(units)==1 else []]]
    result=[]
    for o in items:
        groups={}
        for a in o['rows']:
            v,keys=groups.setdefault(a['name'],[0,[]])
            groups[a['name']][0]+=a['won']
            keys.append(a['cell'])
        rows=[[k,v,', '.join(keys)] for k,(v,keys) in groups.items()]
        assert sum(row[1] for row in rows)==r['total']+o['gap_won']
        if not any(re.fullmatch('매출원가|매출총이익|영업이익',flat(k)) for k in groups):
            result.append([o['method'] or o['axis'] or '공시 항목',rows])
    return sorted(result,key=lambda item:all(flat(x[0]) in ('제품','제품매출','상품','상품매출','기타','기타매출','용역','용역등','제품/상품') for x in item[1]))


if __name__=='__main__':
    displays={r['code']:summaries(r,p) for r,p in zip(rs,packets,strict=True)}
    print([(r['company'],len(displays[r['code']][0][1])) for r in rs if not r['checked']])
    print(save(root,'summaries',dict(frozen=H,displays=displays)))
