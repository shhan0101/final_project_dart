"""Audit frozen decisions without using prior runs or the selection logic."""
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

from pipeline_paths import DART_XML, RESULTS, SEGMENTS
from table_search50 import Table, clean, reporting_unit
from discontinued_gate import Cell, decide


def check(condition, message):
    if not condition:
        raise ValueError(message)


def audit(r):
    b = (DART_XML / r["code"] / (r["receipt"] + ".xml")).read_bytes()
    check(hashlib.sha256(b).hexdigest() == r["sha"], "공시 변경")
    xml = b.decode("utf-8-sig")
    tables = {}
    inputs = r["rows"] + r["applied"] + r["evidence"] + [r["total"]]
    proof = r.get("proof", {})
    inputs += [proof[k] for k in ("gross", "net") if k in proof]
    wanted = {i["ref"].split(":")[0] for i in inputs}
    for j, m in enumerate(re.finditer(r"<TABLE(?=[\s>])[^>]*>.*?</TABLE>", xml, re.S), 1):
        if "T" + str(j) in wanted:
            t = Table(j, m[0], "", clean(xml[max(0, m.start()-1400):m.start()])[-330:], "")
            t.unit = reporting_unit(t)
            check(t.grid, "공시 표 없음")
            tables[t.id] = t
    ledger = []
    for item in inputs:
        tid, key = item["ref"].split(":")
        tab = tables[tid]
        scale = {"원": 1, "천원": 1000, "백만원": 1000000}[tab.unit]
        raw = tab.cells[key].strip()
        s = raw.replace(",", "")
        check(re.fullmatch(r"-?\d+|\(\d+\)|-", s), "금액 형식 " + raw)
        value = 0 if s == "-" else -int(s[1:-1]) if s.startswith("(") else int(s)
        check(scale == item["scale"] and value * scale == item["amount"], "원문 불일치")
        meta = tab.meta[key]
        ctx = meta.get("ACONTEXT", "")
        if ctx:
            check(ctx.startswith("CFY2026dTQA_") and "ConsolidatedMember" in ctx, "기간 또는 범위")
        if item["role"] == "statement":
            check(ctx and meta.get("ACODE") == "ifrs-full_Revenue", "전사 수익 태그")
        ledger.append([r["code"], r["company"], item["ref"], item["role"], raw,
                       tab.unit, value*scale, meta.get("ACODE", ""), ctx])
    rows = [Cell(**x) for x in r["rows"]]
    total = Cell(**r["total"])
    notes = [Cell(**x) for x in r["evidence"]]
    used = [Cell(**x) for x in r["applied"]]
    check(len(used) <= 1 and r["action"] != "hold", "보류 또는 중복")
    amount = sum(x.amount for x in rows)
    check(amount - total.amount == r["before"], "조정 전 합계")
    checks = 0
    if used:
        cell, = used
        proposals = [(cell, proof)]
        notes = [n for n in notes if n.ref != cell.ref]
        check(notes and all(abs(abs(n.amount)-abs(cell.amount))*2 <= n.scale+cell.scale
                            for n in notes), "별도 주석 근거")
        check(r["before"] * 2 > total.scale + sum(x.scale for x in rows), "불필요한 조정")
        for ev, options in [([], proposals), (notes, []), (notes, proposals * 2)]:
            test = decide(total, rows, ev, options)
            check(test["action"] == "hold" and not test["change"], "반례 실패")
            checks += 1
        if r["action"] == "exclude":
            check(rows.count(cell) == 1 and cell.amount > 0, "부문 제외")
            rows.remove(cell)
        else:
            check(cell.amount < 0 and cell.role == "deduct", "음수 조정")
            rows.append(cell)
        replay = decide(total, rows, notes, proposals)
        check(replay["action"] == "pass" and not replay["change"], "재적용 오류")
        checks += 1
    else:
        # Even a superficially valid adjustment must not change a balanced ledger.
        check(notes, "매출 후보 없음")
        fake = Cell("counterfactual", -abs(notes[0].amount), notes[0].scale, "deduct")
        test = decide(total, rows, notes, [(fake, {"kind": "test"})])
        check(test["action"] == "pass" and not test["change"], "추가 차감")
        checks += 1
    check(len({c.ref for c in rows}) == len(rows), "중복 셀")
    result = sum(c.amount for c in rows)
    gap = result - total.amount
    check(result - amount == r["change"] and gap == r["after"], "재계산 불일치")
    check(2 * abs(gap) <= total.scale + sum(c.scale for c in rows), "반올림 초과")
    return ledger, [r["code"], r["company"], r["route"], r["table"], total.ref,
                    total.amount, amount, r["before"], r["action"], r["change"],
                    used[0].ref if used else "", ", ".join(n.ref for n in notes),
                    result, gap, len(rows), checks, r.get("warning", ""),
                    proof.get("display_only", "")]


def main(path):
    check(re.fullmatch("[A-Za-z0-9_-]+", path), "실행 ID 오류")
    src = RESULTS / "etf765_tags_202609" / "discontinued" / path
    file, = src.glob("frozen-*.json")
    b = file.read_bytes()
    check(hashlib.sha256(b).hexdigest() == file.stem.split("-")[1], "고정본 변경")
    results = json.loads(b)["results"]
    check(len(results) == len({r["code"] for r in results}) == 22, "대상 확인")
    cells, summary = [], []
    for r in results:
        ledger, row = audit(r)
        summary.append(row)
        cells.extend(ledger)
    dest = SEGMENTS.parents[1] / "outputs" / path
    dest.mkdir(exist_ok=True)
    hashes = [file.name]
    def export(name, headers, rows):
        buf = io.StringIO(newline="")
        w = csv.writer(buf)
        w.writerow(headers.split())
        w.writerows(rows)
        data = buf.getvalue().encode("utf-8-sig")
        target = dest / name
        if target.exists():
            check(target.read_bytes() == data, "기존 결과 변경 금지")
        else:
            with target.open("xb") as f:
                f.write(data)
        hashes.append(hashlib.sha256(data).hexdigest() + "  " + name)
    export("cells.csv", "종목코드 회사 셀 역할 원문 단위 원환산 태그 문맥", cells)
    export("audit.csv", "종목코드 회사 경로 최종표 전사셀 전사원 조정전원 조정전오차원 결정 변경액원 반영셀 독립근거셀 최종합계원 차이원 최종셀수 반례수 분류주의 정밀도주의", summary)
    print(*hashes, sep="\n")
    print("최종 셀", sum(row[14] for row in summary), "반례", sum(row[15] for row in summary))


if __name__ == "__main__":
    main(sys.argv[1])
