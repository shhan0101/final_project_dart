"""Separate experiment on 2026Q3 tables with explicit segment, product and subtotal columns."""
from decimal import Decimal
from collections import defaultdict
from epic_diagnosis import firms, data, unpaired, segments, num, compact
from epic_rules_v2 import pair, export


def split(t: dict, total: int) -> tuple | None:
    grid=t['g']
    if t['n'] or not grid or not total:
        return None
    head=list(map(compact,grid[0]))
    if not {'사업부문','품목','매출액'} <= set(head):
        return None
    x,y,z=[head.index(k) for k in ('사업부문','품목','매출액')]
    parts=defaultdict(list)
    gross={}
    adj=net=None
    for i,row in enumerate(grid[1:],2):
        if len(row)<=max(x,y,z) or num(row[z]) is None:
            return None
        seg,product=map(compact,(row[x],row[y]))
        val=int(num(row[z])*t['u'])
        if seg in ('내부거래제거','연결조정'):
            if adj is not None or val>0:return None
            adj=val
        elif seg in ('합계','총계'):
            if net is not None:return None
            net=val
        elif product in ('소계','단순합계','합계'):
            if seg in gross:return None
            gross[seg]=(val,i)
        elif seg and product:
            parts[seg].append((product,val,i))
        else:return None
    if len(gross)<2 or set(gross)!=set(parts) or adj is None or net is None:
        return None
    if any(sum(v for _,v,_ in parts[s])!=gross[s][0] for s in gross):
        return None
    denominator=sum(v for v,_ in gross.values())
    if denominator<=0 or denominator+adj!=net or abs(total-net)*2>t['u']:
        return None
    return gross,parts,denominator,adj,net


def main() -> None:
    out=[]
    for a in firms:
        code=a['종목코드']
        d=data[code]
        matches=[(t['k'],v) for t in d['t'] if (v:=split(t,d['main']))]
        if len(matches)!=1:continue
        k,(gross,parts,denom,adj,net)=matches[0]
        ep=[v for v in unpaired+segments if v['종목코드']==code and v['에픽사업부']]
        links=pair(a['기업'],list(gross),[v['에픽사업부']for v in ep])
        print(a['기업'],k,denom,adj,net)
        for seg,(idx,why) in zip(gross,links):
            for prod,val,row in [('',*gross[seg]),*parts[seg]]:
                ref=ep[idx] if idx is not None and not prod else {}
                out.append(dict(기업=a['기업'],코드=code,구분='제품' if prod else '부문',부문=seg,제품=prod,
                  매출원=val,분모원=denom,조정전비중퍼센트=round(Decimal(val)*100/denom,5),
                  에픽사업부=ref.get('에픽사업부',''),에픽누적원=ref.get('에픽누적',''),표위치=f'T{k}:grid{row}'))
    if out:export('gross_hierarchy.csv',out)


if __name__=='__main__':
    main()

