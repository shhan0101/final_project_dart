"""Local DART segment revenue experiment. No API calls or database writes."""
import argparse
import csv
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

from lxml import etree as ET
from pydantic import BaseModel

BASE = Path(__file__).resolve().parent
Node = ET._Element
UNITS = {"원": 1, "천원": 1000, "백만원": 1000000, "억원": 100000000}


class Cell(BaseModel):
    segment: str
    xml_krw: Decimal
    cell_id: str
    scale: int


class Fact(BaseModel):
    segment: str
    member: str
    concept: str
    context: str
    xbrl_krw: Decimal
    external: bool


def compact(value: str) -> str:
    return re.sub(r"\s+", "", value)


def amount(value: str) -> Decimal:
    value = compact(value).replace(",", "")
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    value = value.replace("△", "-").replace("−", "-")
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", value):
        raise ValueError("금액 확인 필요 " + value[:40])
    return Decimal(value)


def parse(raw: bytes) -> Node:
    return ET.fromstring(raw, ET.XMLParser(resolve_entities=False, no_network=True))


def load_files(folder: Path) -> list[Node]:
    roots = []
    for file in sorted(folder.iterdir()):
        if file.suffix.lower() == ".zip":
            with ZipFile(file) as archive:
                for item in archive.infolist():
                    if item.filename.lower().endswith((".xml", ".xbrl")):
                        roots.append(parse(archive.read(item)))
        elif file.suffix.lower() in (".xml", ".xbrl"):
            roots.append(parse(file.read_bytes()))
    return roots


def labels(roots: list[Node]) -> dict[str, str]:
    result = {}
    for root in roots:
        for link in root.findall(".//{*}labelLink"):
            ns = "{http://www.w3.org/1999/xlink}"
            loc = {x.get(ns+"label"): x.get(ns+"href", "").split("#")[-1].split("_", 1)[-1]
                   for x in link.findall("{*}loc")}
            arcs = {x.get(ns+"to"): loc.get(x.get(ns+"from")) for x in link.findall("{*}labelArc")}
            for x in link.findall("{*}label"):
                key = arcs.get(x.get(ns+"label"))
                if key and x.text and x.get("{http://www.w3.org/XML/1998/namespace}lang", "").startswith("ko") and x.get(ns+"role", "").endswith("/label"):
                    result[key] = re.sub(r"\s*\[구성요소\]$", "", x.text.strip())
    return result


def extract_facts(roots: list[Node], start: date, end: date) -> list[Fact]:
    names = labels(roots)
    result = []
    for root in roots:
        if ET.QName(root).localname != "xbrl":
            continue
        units = {u.get("id") for u in root.findall("{*}unit")
                 if u.findtext("{*}measure", "").strip().split(":")[-1] == "KRW"}
        contexts = {}
        for ctx in root.findall("{*}context"):
            if (ctx.findtext(".//{*}startDate"), ctx.findtext(".//{*}endDate")) != (str(start), str(end)):
                continue
            dims = {m.get("dimension", "").split(":")[-1]: (m.text or "").strip().split(":")[-1]
                    for m in ctx.findall(".//{*}explicitMember")}
            if dims.get("ConsolidatedAndSeparateFinancialStatementsAxis") != "ConsolidatedMember":
                continue
            member = dims.get("OperatingSegmentsAxis") or dims.get("ReportableSegmentsAxis")
            if member and len(dims) == 2 and ctx.find(".//{*}typedMember") is None:
                contexts[ctx.get("id")] = member
        for f in root.xpath("./*[@contextRef]"):
            ref = f.get("contextRef")
            concept = ET.QName(f).localname
            if ref not in contexts or f.get("unitRef") not in units or not f.text:
                continue
            if not re.search("revenue|sales", concept, re.I):
                continue
            member = contexts[ref]
            result.append(Fact(segment=names.get(member, member.removesuffix("Member")),
                               member=member, concept=concept, context=ref, xbrl_krw=amount(f.text),
                               external=concept.lower() in {"revenuefromexternalcustomers", "revenuesfromexternalcustomers"}))
    return result


def read_table(table: Node, ident: str, scale: int) -> list[Cell]:
    rows = table.xpath("./TR|./THEAD/TR|./TBODY/TR|./TFOOT/TR")
    if table.xpath(".//*[@ROWSPAN>1 or @COLSPAN>1]"):
        raise ValueError("병합 셀")
    grid = [[" ".join("".join(c.itertext()).split()) for c in row.xpath("./TH|./TD|./TE")] for row in rows]
    if len(grid) < 2 or len(set(map(len, grid))) != 1 or len(grid[0]) < 3 and len(grid) < 3:
        raise ValueError("표 구조")
    external = {"외부매출액", "외부매출", "외부고객매출액", "외부고객매출", "외부고객수익",
                "외부고객으로부터의수익", "외부고객으로부터의매출액"}
    points = [(r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if compact(v) in external]
    if len(points) != 1:
        raise ValueError("외부매출 행 또는 열 불명확")
    r, c = points[0]
    if bool(r) == bool(c):
        raise ValueError("헤더 위치")
    cells, totals = [], []
    for i in range(1, len(grid[0]) if r else len(grid)):
        name, y, x = (grid[0][i], r, i) if r else (grid[i][0], i, c)
        value = amount(grid[y][x]) * scale
        if compact(name) in {"계", "합계", "총계", "연결합계"}:
            totals.append(value)
        elif not name or re.search("조정|제거|소계|전기|당기|개월|누적", compact(name)):
            raise ValueError("부문명 확인 필요")
        else:
            cells.append(Cell(segment=name, xml_krw=value, scale=scale, cell_id=f"{ident}:R{y+1}C{x+1}"))
    if not cells or len(set(compact(x.segment) for x in cells)) != len(cells):
        raise ValueError("부문 중복 또는 없음")
    if len(totals) != 1 or abs(sum(x.xml_krw for x in cells) - totals[0]) > Decimal(scale)/2:
        raise ValueError("표 합계 검산 실패")
    return cells


def extract_xml(doc: Node, receipt: str) -> tuple[list[Cell], list[str]]:
    connected = segment = current = False
    scale = 0
    groups, issues = [], []
    index = 0
    for node in doc.xpath("//TITLE|//P[not(ancestor::TABLE)]|//TABLE[not(ancestor::TABLE)]"):
        s = compact("".join(node.itertext()))
        if node.tag == "TITLE" and "재무제표주석" in s:
            connected = "연결재무제표주석" in s
            segment = current = False
            scale = 0
        if node.tag == "TABLE":
            index += 1
        if not connected:
            continue
        if node.tag != "TABLE":
            if re.search(r"영업부문|보고부문|부문별?정보|부문별보고", s):
                if not segment:
                    current = False
                    scale = 0
                segment = True
            elif node.tag == "TITLE" or re.match(r"^\d+[.)]", s) or re.search("지역별|제품별", s):
                segment = False
            if re.search(r"전(기|분기|반기|년)|3개월", s):
                current = False
            elif re.search("당기|당분기|당반기|당누적", s):
                current = True
        if "단위" in s:
            scale = 0
        if unit := re.search(r"단위[:：](백만원|천원|억원|원)", s):
            scale = UNITS[unit[1]]
        if node.tag != "TABLE" or not segment or "외부" not in s:
            continue
        ident = f"{receipt}:T{index}"
        try:
            if not current or not scale or re.search("전반기|전분기|전기|3개월|지역별|제품별", s):
                raise ValueError("당기 범위 또는 단위 확인 필요")
            groups.append(read_table(node, ident, scale))
        except ValueError as exc:
            issues.append(f"{ident} {exc}")
    if len(groups) != 1:
        return [], issues + [f"적합한 원문 표 {len(groups)}개"]
    return groups[0], issues


def compare(cell: Cell, facts: list[Fact]) -> dict:
    candidates = [f for f in facts if compact(f.segment) == compact(cell.segment)]
    values = {f.xbrl_krw for f in candidates if f.external}
    row = cell.model_dump()
    if len(values) != 1:
        return dict(row, comparison="REVIEW" if candidates else "NO_CANDIDATE")
    value = values.pop()
    diff = value - cell.xml_krw
    return dict(row, xbrl_krw=value, diff_krw=diff,
                comparison="MATCH" if abs(diff) <= Decimal(cell.scale)/2 else "MISMATCH")


def save(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="접수번호별 하위 폴더가 있는 경로")
    parser.add_argument("--start", type=date.fromisoformat)
    parser.add_argument("--end", type=date.fromisoformat)
    args = parser.parse_args()
    if args.input:
        if not args.start or not args.end or args.end < args.start:
            parser.error("--start YYYY-MM-DD --end YYYY-MM-DD 필요")
        folders = sorted(p for p in args.input.iterdir() if p.is_dir() and p.name.isdigit())
        if not folders:
            parser.error("숫자로 된 접수번호 폴더가 없습니다")
        start, end = args.start, args.end
    else:
        if args.start or args.end:
            parser.error("실제 데이터에는 --input 필요")
        folders = [BASE/"demo"]
        start, end = date(2025, 1, 1), date(2025, 6, 30)
    dest = BASE/"results"/(f"{start}_{end}" if args.input else "demo")
    dest.mkdir(exist_ok=True, parents=True)
    summary, rows, facts_out = [], [], []
    for folder in folders:
        receipt = folder.name
        issues, facts, cells = [], [], []
        try:
            roots = load_files(folder)
            docs = [root for root in roots if ET.QName(root).localname == "DOCUMENT"]
            if len(docs) == 1:
                cells, issues = extract_xml(docs[0], receipt)
            else:
                issues.append(f"DOCUMENT {len(docs)}개")
            facts = extract_facts(roots, start, end)
            if not facts:
                issues.append("조건에 맞는 XBRL 후보 없음")
        except Exception as exc:
            issues.append(f"{type(exc).__name__} {exc}")
        results = [dict(rcept_no=receipt, **compare(cell, facts)) for cell in cells]
        rows.extend(results)
        facts_out.extend(dict(rcept_no=receipt, **f.model_dump()) for f in facts)
        counts = {key: sum(row["comparison"] == key for row in results)
                  for key in ("MATCH", "MISMATCH", "REVIEW", "NO_CANDIDATE")}
        summary.append(dict(rcept_no=receipt, xml_cells=len(cells), xbrl_candidates=len(facts),
                            **counts, notes=" / ".join(issues)))
        print(receipt, counts, *issues)
    save(dest/"summary.csv", list(summary[0]), summary)
    save(dest/"comparison.csv", ["rcept_no", *Cell.model_fields, "xbrl_krw", "diff_krw", "comparison"], rows)
    save(dest/"facts.csv", ["rcept_no", *Fact.model_fields], facts_out)
    print(dest)


if __name__ == "__main__":
    main()
