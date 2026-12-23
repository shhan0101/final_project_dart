"""Offline 22-filing regression. No old amounts, prompts, results or model calls."""
from pipeline_paths import EXPERIMENTS, DART_XML, CODE_DIR
import csv
import hashlib
import io
import json
from dataclasses import asdict
from pathlib import Path
import re

from discontinued_gate import Cell, close, decide

FIXTURE = EXPERIMENTS / "discontinued22_fixture.json"
CONT = "ContinuingAndDiscontinuedOperationsAxis"
GROSS = "AggregateContinuingAndDiscontinuedOperationsMember"
STOP = "DiscontinuedOperationsMember"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fact(f, role="business"):
    return Cell(f["table"] + ":" + f["cell"], f["won"], f["scale"], role)


def bridges(parts, facts, total, display_totals=()):
    # Only an explicitly combined axis can authorize a separate table.
    if not parts or not all(p["dims"].get(CONT) == GROSS for p in parts):
        return []
    amount = Cell("sum", sum(p["won"] for p in parts), sum(p["scale"] for p in parts))
    proposals = []
    for b in facts:
        if b["dims"] != {CONT: STOP} or b["table"] == parts[0]["table"]:
            continue
        local = [f for f in facts if f["table"] == b["table"]
                 and f["cell"].split("C")[0] == b["cell"].split("C")[0]]
        gross = [fact(f) for f in local if f["dims"] == {CONT: GROSS}]
        # A displayed total is corroboration only, never a monetary input.
        printed = [f for f in display_totals if f["table"] == b["table"]
                   and f["cell"].split("C")[0] == b["cell"].split("C")[0]]
        net = [fact(f) for f in local if not f["dims"]] + [fact(f) for f in printed]
        if len(gross) != 1 or len(net) != 1:
            continue
        g, n = gross[0], net[0]
        signed = fact(b, "deduct")
        adjusted = Cell("net", g.amount + signed.amount, g.scale + signed.scale)
        if not (close(amount, g) and close(adjusted, total) and close(n, total)):
            continue
        proof = dict(kind="별도 조정표", gross=asdict(g), net=asdict(n))
        if printed:
            if adjusted.amount != n.amount or not (g.scale == n.scale == signed.scale):
                continue
            proof["display_only"] = "합계 ADECIMAL=0, 표시단위와 불일치. 표내 등식 확인용"
        elif not close(adjusted, n):
            continue
        proposals.append((signed, proof))
    return proposals


def tagged(group, fs, total, evidence):
    from etf_tag_tables import SEG, SC, ok
    from discontinued_scan import stop
    tid, code = group["table"], group["code"]
    facts = [f for f in fs if f["code"] == code and ok(f)]
    rows, proposals = [], []
    for f in group["parts"] + group["extra"] + group["adjustments"]:
        if f["dims"].get(SEG) == STOP and f["won"] > 0:
            member = fact(f, "member")
            rows.append(member)
            proposals.append((member, dict(kind="원표 중단영업 부문")))
        elif stop(f["dims"]):
            proposals.append((fact(f, "deduct"), dict(kind="원표 중단영업 조정")))
        else:
            rows.append(fact(f, "adjustment" if f in group["adjustments"] else "business"))
    for f in facts:
        if (f["table"] == tid and set(f["dims"]) == {SC}
                and f["dims"][SC].startswith("DiscontinuedOperationsReconciling")):
            proposals.append((fact(f, "deduct"), dict(kind="동일표 중단영업 조정열")))
    printed = [f for f in fs if f["code"] == code and not f["dims"] and not ok(f)
               and f["dec"] == "0" and f["neg"] != "Y" and f["won"] is not None
               and f["scale"] and f["scale"] > 1
               and re.search(r"단위\s*[:：]\s*" + re.escape(f["unit"]) + r"\s*\)", f["pre"])]
    proposals.extend(bridges(group["parts"], facts, total, printed))
    # A bridge cell is not independent evidence for itself.
    proposed = {p.ref for p, _ in proposals}
    evidence = [e for e in evidence if e.ref not in proposed]
    return decide(total, rows, evidence, proposals)


def replay_table(xml, entry, total, evidence):
    from etf_tag_scan import TABLES, Table, clean, reporting_unit, SCALES, won
    from verify_selected import pos
    from extract_selected import Grid
    tid = entry["table"]
    m = next(m for i, m in enumerate(TABLES.finditer(xml), 1) if "T" + str(i) == tid)
    t = Table(int(tid[1:]), m[0], "", clean(xml[max(0, m.start()-1400):m.start()])[-330:], "")
    t.unit = reporting_unit(t)
    grid = Grid(t)
    rows, proposals = [], []
    items = entry.get("items") or [{"value": k} for g in entry["groups"] for k in g]
    for item in items:
        key = item["value"]
        label = t.cells[item["label"]] if "label" in item else ""
        y, x = pos(key)
        if label and item["label"] not in grid.left(y, x) + grid.head(y, x):
            raise ValueError("원표 명칭 불일치")
        ctx = t.meta[key].get("ACONTEXT", "")
        if ctx and not ctx.startswith("CFY2026dTQA_"):
            raise ValueError("당기 누적 이외 셀")
        addr = tid + ":" + key
        n = won(t, key, t.unit)
        if re.search(r"중단\s*(영업|사업)", label):
            if not item["adjustment"] or "조정" not in label:
                raise ValueError("중단영업 조정 근거 불명확")
            proposals.append((Cell(addr, n, SCALES[t.unit], "deduct"),
                              dict(kind="원표 명시 조정행", label=label)))
        else:
            role = "adjustment" if item.get("adjustment") else "business"
            rows.append(Cell(addr, n, SCALES[t.unit], role))
    result = decide(total, rows, evidence, proposals)
    if "지역별매출" in re.sub(r"\s+", "", t.pre[-90:]):
        result["warning"] = "지역표, 사업부 분류 보류"
    return result


def run_one(job, entry):
    from etf_tag_scan import scan
    from discontinued_scan import collect
    from discontinued_review import reconcile
    from etf_tag_tables import company, split, cross
    filing = scan(job)
    code = filing["stock"]
    if entry["receipt"] != filing["receipt"] or entry["sha"] not in (
            filing["sha"], filing["index_sha"]):
        raise ValueError("공시 변경 " + code)
    scope, ref, fs = company(filing)
    if scope != "연결" or not ref or ref["code"] != "ifrs-full_Revenue":
        raise ValueError("연결 누적 매출 확인 필요 " + code)
    total = fact(ref, "statement")
    # No segment probes or amount gaps enter the evidence collector.
    review = reconcile(collect(filing, probe=False))
    candidates = [f for f in review["candidates"]
                  if f.get("role") in ("손익주석", "명시 합계", "조정표") or f["code"] == "XML"]
    evidence = [fact(f, "revenue") for f in candidates]
    attempts = []
    if "table" in entry:
        xml = (DART_XML / code / (entry["receipt"] + ".xml")).read_bytes()
        if sha(xml) != filing["sha"]:
            raise ValueError("공시 변경")
        result = replay_table(xml.decode("utf-8-sig"), entry, total, evidence)
        tid, route = entry["table"], "XML 셀 재생"
    else:
        route = "XBRL 재추출"
        # Preserve standard candidate order. Cross tables are eligible when
        # there is no verified split. Never search for a subset of rows.
        result, tid = None, None
        for build in (split, cross):
            for g in build(fs, ref, defer_discontinued=True):
                if g["reason"]:
                    attempts.append([g["table"], g["reason"]])
                    continue
                tid = g["table"]
                result = tagged(g, fs, total, evidence)
                attempts.append([tid, result["action"], result["before"], result["reason"]])
                if result["action"] != "hold":
                    break
            if result and result["action"] != "hold":
                break
        if result is None:
            result = decide(total, [], evidence)
    return dict(code=code, company=job["name"], receipt=entry["receipt"], sha=filing["sha"],
                scope=scope, table=tid, route=route, evidence=list(map(asdict, evidence)),
                candidates=candidates, attempts=attempts, **result)


def main(args):
    if len(args) != 2 or args[1] != "--discontinued22" or not re.fullmatch("[a-zA-Z0-9_-]+", args[0]):
        raise SystemExit("run.cmd RUN_ID --discontinued22 (offline only)")
    fixture = FIXTURE.read_bytes()
    cohort = json.loads(fixture)
    from etf_tag_scan import jobs, OUT, PERIOD
    roster = {j["stock"]: j for j in jobs()}
    if len(cohort) != 22 or len({e["stock"] for e in cohort}) != 22:
        raise ValueError("고정 표본 확인 필요")
    dest = OUT / "discontinued" / args[0]
    dest.mkdir(parents=True, exist_ok=False)
    scripts = ["discontinued22", "discontinued_gate", "discontinued_scan",
               "discontinued_review", "etf_tag_scan", "etf_tag_tables", "etf_tag_report",
               "axis828_reconcile", "verify_selected", "table_search50"]
    config = dict(period=PERIOD, fixture=sha(fixture), cohort=cohort, model_calls=0,
                  retries=0, check="half display unit per independent cell",
                  scripts={s: sha((CODE_DIR / (s + ".py")).read_bytes()) for s in scripts})
    results = [run_one(roster[e["stock"]], e) for e in cohort]
    buf = io.StringIO(newline="")
    w = csv.writer(buf)
    w.writerow("코드 기업 경로 표 전사원 조정전차이원 처리 변경액원 최종차이원 허용한도원 적용셀 사유 분류주의".split())
    for r in results:
        w.writerow([r["code"], r["company"], r["route"], r["table"], r["total"]["amount"],
                    r["before"], r["action"], r["change"], r["after"], r["twice_limit"]/2,
                    ",".join(x["ref"] for x in r["applied"]), r["reason"], r.get("warning", "")])
    data = json.dumps(dict(config=config, results=results), ensure_ascii=False, indent=2).encode()
    for name, b in [("frozen", data), ("summary", buf.getvalue().encode("utf-8-sig"))]:
        path = dest / (name + "-" + sha(b) + (".json" if name == "frozen" else ".csv"))
        with path.open("xb") as f:
            f.write(b)
        print(path)
    if any(r["action"] == "hold" for r in results):
        raise SystemExit("검토 대상 있음")
