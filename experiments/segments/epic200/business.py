"""Supplementary business descriptions, deliberately separate from IFRS segments."""
import re
from collections import defaultdict

from hierarchy import c


def business_table(t: c.Table, period: str, target: int) -> list[dict]:
    if not t.scale or len(t.grid)<2:
        return []
    g = [[c.compact(t.cells.get(x,"")) for x in row] for row in t.grid]
    if min(map(len,g))<3:
        return []
    h = g[0]
    year, q = period[:4], int(period[-1])
    quarter = ("1분기","반기","3분기","사업연도")[q-1]

    def valid_period(label: str) -> bool:
        years = re.findall(r"20\d{2}년",label)
        if years and years[0]!=year+"년":
            return False
        return ((quarter in label and "전기" not in label and "전분기" not in label)
                or (f"{year[2:]}.01.01" in label and f"{year[2:]}.{q*3:02}." in label))

    def krw(i: int,j: int) -> int:
        if g[i][j] in ("","-"):
            raise ValueError("blank amount")
        return int(c.amount(g[i][j])*t.scale)

    def verified(items: dict, total: int, adjustment: int=0) -> list[dict]:
        if not items or abs(total-target)*2>t.scale:
            return []
        ids=[t.grid[i][j] for pairs in items.values() for i,j in pairs]
        if len(ids)!=len(set(ids)) or "" in items:
            return []
        rows=[dict(공시명=name,규칙원=str(sum(krw(i,j) for i,j in pairs)),
                   원문위치=f"T{t.number}:"+"+".join(t.grid[i][j] for i,j in pairs),
                   기준="BUSINESS_GROSS" if adjustment else "BUSINESS",에픽명="",연결근거="")
              for name,pairs in items.items()]
        if sum(int(r["규칙원"]) for r in rows)+adjustment!=total:
            return []
        return rows

    parts=defaultdict(list)
    if "사업부문" in h and "매출유형" in h and "품목" in h and valid_period(h[4] if len(h)>4 else ""):
        if g[-1][0]!="합계" or not any(row[0]=="소계" for row in g):
            return []
        subtotal=False
        for i,row in enumerate(g[1:-1],1):
            if row[3]=="합계":
                if row[0]=="소계":
                    if subtotal or sum(krw(y,x) for pairs in parts.values() for y,x in pairs)!=krw(i,4):
                        return []
                    subtotal=True
                elif not subtotal:
                    parts[row[1]].append((i,4))
                else:
                    return []
            elif len(set(row[:4]))==1:
                parts[row[0]].append((i,4))
            elif row[3] not in ("수출","내수"):
                return []
        return verified(parts,krw(-1,4)) if subtotal else []
    if h[:2]==["사업부문","사업부문"] and "품목" in h and g[-1][0]=="합계":
        cols=[i for i,x in enumerate(h) if "매출액" in x and valid_period(x)]
        if len(cols)!=1:
            return []
        col=cols[0]
        by_parent=defaultdict(list)
        for i,row in enumerate(g[1:-1],1):
            by_parent[row[0]].append(i)
        for name,index in by_parent.items():
            i=index[-1]
            if len(index)>1 and g[i][1]!=name+"계":
                return []
            parts[name].append((i,col))
        return verified(parts,krw(-1,col))
    if "품목" in h and "영업유형" in h and [x[0] for x in g[-3:]]==["단순합계","내부거래","순매출액"]:
        col=h.index("품목")+1
        if col>=len(h) or not valid_period(h[col]) or krw(-3,col)+krw(-2,col)!=krw(-1,col):
            return []
        for i,row in enumerate(g[1:-3],1):
            parts[row[col-1]].append((i,col))
        return verified(parts,krw(-1,col),krw(-2,col))
    if h[:2]==["사업부문","구분"] and valid_period(h[2]) and g[1][2]=="금액":
        for i,row in enumerate(g[2:],2):
            if row[1]=="매출액" and row[0] not in ("소계","합계"):
                parts[row[0]].append((i,2))
        if parts:
            return verified(parts,sum(krw(i,j) for group in parts.values() for i,j in group))
    if len(g)>3 and valid_period(g[1][1]) and g[2][-2:]==["연결조정","합계"] and g[3][0]=="매출액":
        for j,label in enumerate(g[2][1:-2],1):
            parts[label].append((3,j))
        return verified(parts,krw(3,-1),krw(3,-2))
    return []


def supplemental(xml: str, period: str, target: int) -> list[dict]:
    start = xml.find('AASSOCNOTE="D-0-2-0-0"')
    end = xml.find('AASSOCNOTE="D-0-3-0-0"')
    if not 0<start<end:
        return []
    candidates=[]
    for m in re.finditer(r"<TABLE .*?</TABLE>", xml[start:end],re.S):
        raw=m[0]
        if "매출" not in raw or not re.search("사업부문|품목|연결조정",c.compact(c.clean(raw))):
            continue
        pos=start+m.start()
        t=c.table(xml.count("<TABLE ",0,pos)+1, raw,xml[pos-900:pos])
        try:
            result=business_table(t,period,target)
        except (ValueError,ArithmeticError,IndexError):
            continue
        if result:
            candidates.append(result)
    return candidates[0] if len(candidates)==1 else []
