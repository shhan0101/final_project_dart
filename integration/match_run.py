"""Read one pinned DART run and hand each company to the V3 matcher."""
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import sleep
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "theme_match_v3" / "scripts" / "theme_match"
TAXONOMY = THEME / "themes31.json"
sys.path[:0] = [str(ROOT / "revenue_extraction"), str(ROOT)]
import selection_trial50 as trial
import report_period


def guard(event, args):
    if event == "open" and args[:2] == (str(TAXONOMY), "r") and TAXONOMY.resolve() == TAXONOMY:
        return
    trial.guard(event, args)


if __name__ == "__main__":
    trial.LIVE = "--live" in sys.argv
    sys.addaudithook(guard)
    report_period.ACTIVE = report_period.pinned_period(sys.argv[1])

from batch33_start import folder, one, read, save, MODEL
from dart_section_mcp import Filing
from detail_limits import rounding_limit, total_scale, parts_limit
from detail_pilot import SCALES
from stage3 import eligible
from recover_stage3 import finish
from theme_match_v3.scripts.theme_match.report_parts import extract_parts
from theme_match_v3.scripts.theme_match.llm import Budget, BudgetExceeded, MAX_TOKENS
from theme_match_v3.scripts.theme_match import match_themes as matcher


def composition_rows(x, record):
    for group in record["composition"]["groups"]:
        parent = x["parents"][int(group["segment"][1:]) - 1]
        if parent["adjustment"] or parent["name"] != group["name"]:
            raise ValueError("parent mismatch")
        for part in group["parts"]:
            if part["kind"] == "unallocated" and len(group["parts"]) == 1:
                yield (group["name"], group["parent"], group["weight"], "parent",
                       parent["table"] + ":" + parent["value"])
            else:
                yield (group["name"] + " / " + part["label"], part["amount"],
                       part["weight"], part["kind"], part["ref"])


def product_rows(x):
    rows, unit, _ = x["projection"]
    gap = sum(r[1] for r in rows) - x["total"]
    if x.get("product_cells"):
        limit = parts_limit(total_scale(x), x["product_cells"])
    else:
        limit = rounding_limit(total_scale(x), (SCALES[unit] for r in rows for _ in r[2].split(",")))
    if abs(gap) > limit or gap != x["product_gap"]:
        raise ValueError("product total mismatch")
    base = sum(r[1] for r in rows if not r[3])
    if base <= 0:
        raise ValueError("invalid product base")
    for name, amount, cells, adjustment, *_ in rows:
        if not adjustment:
            yield name, amount, amount / base, "product", x["final_table"] + ":" + cells


def convert(dest, source, x):
    code = x["code"]
    company = {k: x[k] for k in ("code", "company", "receipt", "filing_sha", "total")}
    company.update(currency=x.get("currency", "KRW"), scope=x.get("scope"), source=source.name, items=[])
    held = dest / "stage3_review" / code
    if held.exists():
        path = unique(held,"held")
        record = read(path)
        if (record["source"] != source.name or record["status"] != "REVIEW"
                or any(record[k]!=company[k] for k in ("code","receipt","filing_sha"))):
            raise ValueError("stage three review mismatch")
        return dict(company,review=record["reason"],weight_review=path.name)
    if x["level"] == "REVIEW" or (x.get("errors") and not eligible(x)):
        path = unique(dest / "recovery3" / code, "result")
        record = read(path)
        if any(record[k] != company[k] for k in ("code", "receipt", "filing_sha", "currency", "total")):
            raise ValueError("recovery filing mismatch")
        company["recovery"] = path.name
        if record["status"] != "기존 검산 복원":
            return dict(company, review=record["why"] or "복구 보류")
        if not x["checked"] or record["parts"] != [
            dict(p, kind="adjustment" if p["adjustment"] else "사업부") for p in x["parents"]
        ]:
            raise ValueError("recovery source mismatch")
        checked = finish(x, record["parts"], record["status"])
        if any(record[k] != v for k, v in checked.items()):
            raise ValueError("recovery mismatch")
        rows = ((r["name"], r["krw"], r["weight"], "parent", r["table"] + ":" + r["cell"])
                for r in record["theme"])
    elif eligible(x):
        held = dest / "weight_review" / code
        if held.exists():
            path = unique(held, "held")
            review = read(path)
            if (review["source"] != source.name or review["status"] != "REVIEW"
                    or any(review[k] != company[k] for k in ("code", "receipt", "filing_sha"))):
                raise ValueError("weight review mismatch")
            return dict(company, review=review["reason"], weight_review=path.name)
        path = unique(dest / "composition" / code, "frozen")
        record = read(path)
        if record["source"] != source.name or record["company_total"] != x["total"]:
            raise ValueError("composition source mismatch")
        company.update(composition=path.name, method=record["composition"]["method"])
        rows = composition_rows(x, record)
    elif x["level"] in ("PRODUCT", "SEGMENT_PRODUCT") and x.get("product_checked"):
        record = x
        rows = product_rows(x)
    else:
        return dict(company, review="검산 결과 미확보")
    if any(record[k] != company[k] for k in ("code", "receipt", "filing_sha")) or record.get("currency", "KRW") != company["currency"]:
        raise ValueError("filing mismatch")
    for i, (name, amount, weight, kind, ref) in enumerate(rows):
        company["items"].append(dict(segment_id=f"{code}-{i}", segment_name=name,
                                     segment_revenue=amount, weight=weight, kind=kind, ref=ref,
                                     parent_name=name.split(" / ", 1)[0] if kind != "product" else None))
    weights = [r["weight"] for r in company["items"]]
    if any(not 0 <= w <= 1 for w in weights) or not math.isclose(sum(weights), 1, abs_tol=1e-10, rel_tol=0):
        return dict(company, items=[], review="비중 확인 필요")
    return company


def unique(directory, tag):
    paths = list(directory.glob(tag + "-*.json"))
    if len(paths) != 1:
        raise ValueError(f"{directory}에서 {tag} 결과 {len(paths)}개 발견. 고정 파일 1개 필요")
    return paths[0]


def finance_company(row, source, xml):
    """Build V3 inputs from pinned financial disclosures, without general extraction."""
    from revenue_route import check_handoff
    code = row["code"]
    if row["route"] != "finance" or row["period"] != report_period.ACTIVE.context:
        raise ValueError("financial period or route mismatch")
    company = {k: row[k] for k in ("code","company","receipt","filing_sha","scope","currency","total")}
    company.update(source=source.name, method="finance_"+row["finance_basis"], items=[],
                   total_source=row["total_source"], statement_cell=row["source_cell"])
    ref = row["total_source"]
    if ref and (ref["amount"] != row["total"] or not ref["context"].startswith(row["period"]+"_")):
        raise ValueError("financial total mismatch")
    if row["finance_basis"] == "segments":
        parts,_ = check_handoff(row,dict(revenue=row),xml)
        company["adjustments"] = [p for p in parts if p["adjustment"]]
        segments = [p for p in parts if not p["adjustment"]]
        base = sum(p["krw"] for p in segments)
        if base <= 0 or any(p["krw"] < 0 for p in segments):
            return dict(company, review="금융 사업부 비중 확인 필요")
        for i,p in enumerate(segments):
            company["items"].append(dict(segment_id=f"{code}-{i}",kind="finance_segment",
                segment_name=p["name"],parent_name=p["name"],segment_revenue=p["krw"],
                weight=p["krw"]/base,ref=p["table"]+":"+p["value"]))
    elif row["finance_basis"] == "single" and not row["parents"]:
        if not ref and row["total"] is not None:
            raise ValueError("financial total has no source")
        company["items"].append(dict(segment_id=code+"-0",kind="finance_single",
            segment_name=row["company"],segment_revenue=row["total"],weight=1,
            ref=ref["table"]+":"+ref["cell"] if ref else None))
    else:
        raise ValueError("invalid financial basis")
    return company


def prepare(dest):
    cfg = unique(dest, "config")
    config = read(cfg)
    cohort = one(dest, "cohort")
    frozen = unique(cfg.with_suffix(""), "frozen")
    batch = read(frozen)
    if cohort.get("holdings") and any(
            err[1] in {"OpenAIConnectionError", "APIConnectionError", "APITimeoutError"}
            for row in batch["results"] for err in row.get("errors", [])):
        raise ValueError("모델 연결이 끊긴 2차 결과가 있어 테마 게시 전 복구가 필요합니다")
    if (config["cohort"] != cohort or batch["settings"] != cfg.name
            or report_period.from_context(cohort["period"]) != report_period.ACTIVE or cohort["source"] != "DART XML"):
        raise ValueError("run configuration mismatch")
    companies = []
    seen = set()
    for job, x in zip(cohort["cohort"], batch["results"], strict=True):
        code = x["code"]
        if code in seen or (code, x["receipt"]) != (job["code"], job["receipt"]):
            raise ValueError("cohort mismatch")
        seen.add(code)
        filing = Filing(code, x["receipt"], x["filing_sha"])
        source = unique(cfg.with_suffix(""), code)
        if read(source) != x:
            raise ValueError("stage two row mismatch")
        company = convert(dest, source, x)
        parts = extract_parts(filing.xml)
        companies.append((company, parts))
    meta = dict(settings=cfg.name, source=frozen.name, period=cohort["period"])
    if cohort.get("holdings"):
        snapshot = unique(dest,"holdings")
        if snapshot.name != cohort["holdings"]:
            raise ValueError("ETF snapshot mismatch")
        meta.update(holdings=snapshot.name,base_date=cohort["base_date"],unavailable=cohort["unavailable"])
    if cohort.get("finance_source"):
        source = unique(dest, "finance")
        if source.name != cohort["finance_source"]:
            raise ValueError("financial source mismatch")
        meta["finance_source"] = source.name
        for code,row in zip(cohort["finance_codes"],read(source),strict=True):
            if code in seen or row["code"] != code:
                raise ValueError("financial cohort mismatch")
            seen.add(code)
            xml = Filing(code,row["receipt"],row["filing_sha"]).xml
            companies.append((finance_company(row,source,xml),extract_parts(xml)))
    return meta, companies


def run(dest, live, db=None):
    if db is not None and not live:
        raise ValueError("DB output requires live matching")
    meta, companies = prepare(dest)
    period = report_period.from_context(meta["period"])
    print("테마 매칭 V3", period.label, len(matcher.THEMES))
    system = matcher.SYSTEM + f"\n대상 공시 기간은 {period.label}이다." + "\n항목명에서 / 뒤는 세부 품목이다. 각 품목의 매출 근거로 판단한다."
    budget = Budget(max_calls=2*len(companies),max_cost=math.ceil(2*len(companies)/250)) if meta.get("holdings") else Budget()
    store = None
    workers = 5 if meta.get("holdings") and db is not None else 1
    lock = Lock()
    if live:
        from extraction_llm import extraction_model, decide
        client = extraction_model(MODEL, trial.pipeline_api_key(), 180)
        cfg = dict(**meta, matcher="v3", model=MODEL, system=system, schema=matcher.SCHEMA,
            theme_max_calls=budget.max_calls,theme_max_cost=budget.max_cost,workers=workers,
            threshold=matcher.SMALL_SHARE, scripts={p.name: sha256(p.read_bytes()).hexdigest() for p in
            (Path(__file__), TAXONOMY, THEME / "match_themes.py", THEME / "report_parts.py",
             THEME / "llm.py", trial.HERE / "extraction_llm.py")})
        if db is not None:
            from theme_store import ThemeStore
            store = ThemeStore(db, dest.name, cfg, len(companies))
            print("DB run", store.id, flush=True)
        else:
            out = dest / "themes" / uuid4().hex
            settings = save(out, "settings", cfg)
    files = []
    def match(pair):
        company, parts = pair
        code = company["code"]
        calls = []

        def ask(prompt):
            if not live:
                print(code, "prompt", len(prompt))
                return {"segments": []}
            for attempt in range(2):
                with lock:
                    budget.before()
                try:
                    response = decide(client, system, prompt, matcher.SCHEMA, "themes", MAX_TOKENS)
                    break
                except Exception as exc:
                    if type(exc).__name__ not in ("OpenAIConnectionError","APIConnectionError","APITimeoutError"):
                        raise
                    if attempt:
                        raise
                    sleep(10)
            usage = response["usage"]
            with lock:
                budget.add(MODEL, usage["input_tokens"], usage["output_tokens"])
            calls.append(dict(prompt=prompt, **response))
            if response["status"] != "completed":
                return {"segments": []}
            return json.loads(response["output"])

        try:
            mappings = matcher.match_frozen(company, parts, ask, dry=not live)
        except BudgetExceeded as exc:
            company["review"] = str(exc)
            mappings = []
        return company, mappings, calls

    with ThreadPoolExecutor(workers) as pool:
        # Bounded prefetch. Only the main thread holds the DB connection.
        for start in range(0,len(companies),workers*4):
            for company,mappings,calls in pool.map(match, companies[start:start+workers*4]):
                code = company["code"]
                if store is not None:
                    company['theme_usage'] = [c['usage'] for c in calls]
                    store.write(company, mappings)
                elif live:
                    files.append(save(out, code, dict(**company, mappings=mappings, calls=calls)).name)
                print(code, len(company["items"]), company.get("review", ""), flush=True)
    if store is not None:
        return store.finish(budget)
    if live:
        manifest = save(out, "frozen", dict(settings=settings.name, files=files, calls=budget.calls,
                                            estimate_usd=budget.cost))
        print(manifest)
        return manifest


if __name__ == "__main__":
    try:
        if "--theme-db" in sys.argv and trial.LIVE:
            from theme_store import connect
            with connect() as db:
                run(folder(), True, db)
        else:
            run(folder(), trial.LIVE)
    except (ValueError, FileNotFoundError, BudgetExceeded) as error:
        raise SystemExit(f"테마 매칭 중단 • {error}") from error
