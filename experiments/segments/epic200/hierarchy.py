"""Find nested operating-segment disclosures without a company lookup."""
import hashlib
import re
import sys
from collections import defaultdict

from build import ROOT

sys.path.insert(0,str(ROOT))
import collect as c


def nested(t: c.Table, target: int, context: str) -> list[dict]:
    if not t.scale or not t.grid or "ConsolidatedMember" not in context:
        return []
    grid = [[c.compact(t.cells.get(x,"")) for x in line] for line in t.grid]
    for y,line in enumerate(grid):
        if not line or line[0] not in ("매출","매출액","순매출액","수익(매출액)") or y<3:
            continue
        if any(len(header)!=len(line) for header in grid[:y]):
            continue
        headers = grid[:next((i for i in range(y) if grid[i][0]),y)]
        if len(headers)<3 or any(h in ("지역","지역별","지역합계","제품별") for row in headers for h in row):
            continue
        axis = next((row for row in headers if "영업부문" in row and "중요한조정사항" in row),None)
        if not axis:
            continue
        ids=t.grid[y]
        attrs=[t.attrs.get(x,{}) for x in ids[1:]]
        if any(a.get("ACODE")!="ifrs-full_Revenue" or
               a.get("ACONTEXT","").split("_")[0]!=context.split("_")[0] or
               "ConsolidatedMember" not in a["ACONTEXT"] or
               re.search("Geographical|ProductsAndServices|SeparateMember",a["ACONTEXT"])
               for a in attrs):
            continue
        if len(set(ids[1:]))!=len(ids)-1:
            continue
        try:
            vals={i:int(c.amount(t.cells[x])*t.scale) for i,x in enumerate(ids) if i}
        except (ArithmeticError,ValueError):
            continue
        last=len(line)-1
        if abs(vals[last]-target)*2>t.scale or "합계" not in axis[last]:
            continue
        operating=[i for i in range(1,last) if axis[i]=="영업부문"]
        offsets=[i for i in range(1,last) if axis[i]=="중요한조정사항"]
        if len(offsets)!=1 or len(operating)+1!=last-1:
            continue
        parents=defaultdict(list)
        total_cols=[]
        for i in operating:
            name=headers[-2][i]
            if name.endswith("합계"):
                total_cols.append(i)
            else:
                parents[name].append(i)
        if not any(len(v)>1 for v in parents.values()) or len(parents)<2 or "" in parents:
            continue
        groups=[]
        for name,cols in parents.items():
            sub=[i for i in cols if headers[-1][i].endswith("소계")]
            if sub and (len(sub)!=1 or sum(vals[i] for i in cols if i not in sub)!=vals[sub[0]]):
                break
            chosen=sub or cols
            groups.append(dict(공시명=name,규칙원=str(sum(vals[i] for i in chosen)),
                               원문위치=f"T{t.number}:"+"+".join(ids[i] for i in chosen),
                               기준="GROSS",에픽명="",연결근거=""))
        if len(groups)!=len(parents):
            continue
        gross=sum(int(x["규칙원"]) for x in groups)
        if any(vals[i]!=gross for i in total_cols) or gross+vals[offsets[0]]!=vals[last]:
            continue
        return groups
    return []


def revenue_context(xml: str, period: str, target: int) -> str:
    """Identify the current consolidated duration by independent statement amount."""
    statement=xml.partition('AASSOCNOTE="D-0-3-2-0"')[2].partition('AASSOCNOTE="D-0-3-3-0"')[0]
    matches=set()
    for cell in re.finditer(r'<TE\b([^>]*)>([^<]*)</TE>',statement):
        attrs=dict(re.findall(r'(\w+)="([^"]*)"',cell[1]))
        ctx=attrs.get("ACONTEXT","")
        if attrs.get("ACODE")!="ifrs-full_Revenue" or not re.fullmatch(
                rf"CFY{period[:4]}d\w+?_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember",ctx):
            continue
        if period.endswith("Q3") and not ctx.startswith("CFY"+period[:4]+"dTQA_"):
            continue
        if not re.fullmatch(r"-?\d+",attrs.get("ADECIMAL","")):
            continue
        try:
            if c.amount(cell[2]).scaleb(-int(attrs["ADECIMAL"]))==target:
                matches.add(ctx)
        except ArithmeticError:
            continue
    return next(iter(matches)) if len(matches)==1 else ""


def recover(meta: dict, digest: str, period: str) -> list[dict]:
    """Accept only the matching filing hash and a reconciled current statement."""
    if not meta.get("연결원"):
        return []
    receipt=meta["접수번호"]
    if not re.fullmatch(r"\d{14}",receipt):
        return []
    path=ROOT.parents[1]/'data/legacy_input'/receipt/(receipt+".xml")
    if not path.exists():
        return []
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=digest:
        return []
    xml=data.decode("utf-8-sig")
    candidates=[]
    context=revenue_context(xml,period,int(meta["연결원"]))
    if not context:
        return []
    lo=xml.find('AASSOCNOTE="D-0-3-3-0"')
    hi=xml.find('AASSOCNOTE="D-0-3-4-0"')
    if not 0<lo<hi:
        return []
    for match in re.finditer(r"<TABLE .*?</TABLE>",xml[lo:hi],re.S):
        if "ifrs-full_Revenue" not in match[0] or "영업부문" not in match[0]:
            continue
        pos=lo+match.start()
        t=c.table(xml.count("<TABLE ",0,pos)+1,match[0],xml[pos-1200:pos])
        found=nested(t,int(meta["연결원"]),context)
        if found:
            candidates.append(found)
    if not candidates:
        from business import supplemental
        extra=supplemental(xml,period,int(meta["연결원"]))
        if extra:
            candidates.append(extra)
    if len(candidates)!=1:
        return []
    return [dict(r,접수번호=receipt) for r in candidates[0]]
