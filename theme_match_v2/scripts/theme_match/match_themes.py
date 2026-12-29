"""사업부마다 메인 테마 하나와 근거가 있는 서브테마 최대 두 개를 기록한다.

회사마다 AI를 한 번 불러 사업부별 테마와 근거 문장 번호를 받고, 번호에 맞는 원문은 코드가 넣는다.

입력: 사업부 CSV, report_parts/*.json, 팀 DB의 사업부 목록
출력: 01_data/processed/theme_eval/runs/ 결과 CSV와 호출 기록 jsonl
사용: python scripts/theme_match/match_themes.py <사업부 CSV> --model gpt-6-luna [--limit 5] [--dry-run]
"""
import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from llm import Budget, BudgetExceeded, CallFailed, call_json

ROOT = Path(__file__).resolve().parents[2]
PARTS_DIR = ROOT / "01_data/processed/theme_eval/report_parts"
OUT_DIR = ROOT / "01_data/processed/theme_eval/runs"
SMALL_SHARE = 0.01  # 회사 매출에서 이 비율보다 작은 사업부는 AI 없이 '기타'
ETC = "기타"
THEMES = {t["name"]: t["desc"] for t in json.loads(Path(__file__).with_name("themes31.json").read_text(encoding="utf-8"))["themes"]}

RULES = f"""이 사업부가 무엇을 팔아 매출을 내는지로 테마를 정한다.
여러 물건을 팔면 중심이 되는 물건의 테마 하나를 고른다.
theme은 메인 테마다. 주된 사업만으로 분류가 명확하면 sub_themes는 빈 배열이다.
경계가 애매하고 현재 매출에 관련된 다른 산업이 공시에서 확인될 때만 관련도순으로 서브테마를 최대 2개 기록한다.
각 서브테마에 근거 문장 번호와 이유를 따로 적는다. 메인과 중복하거나 기타를 서브로 쓰지 않는다.
근거 부족, 기타 또는 개발 계획만 있는 경우 sub_themes는 빈 배열이다. 서브테마로 매출을 나누지 않는다.
특정 산업에 쓰려고 만든 부품·소재·장비는 그 산업의 테마로 본다. 여러 산업에 두루 쓰이면 제품 자체의 테마로 본다.
사다 파는 사업은 파는 물건의 테마로 본다. 백화점·마트·편의점·면세점처럼 여러 물건을 파는 곳은 소비재/유통로 본다.
지금 매출이 나온다는 문장만 근거로 쓴다. 추진·개발·계획 중이라는 문장은 근거가 아니다.
근거는 보고서 글의 문장 하나를 번호로 답한다. 원문에 없는 지식으로 판단하지 않는다.
무엇을 파는지 알 수 없으면 '{ETC}'를 고르고 근거는 0으로 둔다."""


def obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


SCHEMA = obj({"segments": {"type": "array", "items": obj({
    "segment_id": {"type": "string"},
    "theme": {"type": "string", "enum": list(THEMES)},
    "sub_themes": {"type": "array", "maxItems": 2, "items": obj({
        "theme": {"type": "string", "enum": [t for t in THEMES if t != ETC]},
        "evidence": {"type": "integer", "minimum": 1},
        "reason": {"type": "string"}})},
    "evidence": {"type": "integer"},
    "reason": {"type": "string"}})}})
SYSTEM = ("너는 한국 상장사 정기보고서를 읽고 사업부마다 무엇을 파는지 보고 테마 하나를 고른다. 주어진 글만 보고 판단한다.\n" + RULES
          + "\n\n테마 목록(괄호 안은 예시):\n" + "\n".join(f"- {n} ({d})" for n, d in THEMES.items()))


def split_sentences(parts):
    """보고서 세 절 → [(절 이름, 문장)]. 문장 번호는 1부터 이 순서다."""
    return [(k, s) for k, v in parts.items() if v for line in v.split("\n") for s in re.split(r"(?<=다\.)\s+", line) if s]


def company_segments(codes):
    """(회사, 기간) → 사업부 목록 [id, 이름, 매출, 회사 매출]."""
    from team_db import connect
    out = defaultdict(list)
    with connect() as c:
        rows = c.execute("""select f.company_code, f.period, s.id, s.segment_name, s.segment_revenue, f.revenue
            from financial.business_segments s join financial.company_financials f on f.id = s.financial_id
            where f.source = 'DART' and f.company_code = any(%s) order by s.id""", (list(codes),)).fetchall()
    for code, period, *seg in rows:
        out[(code, period)].append(seg)
    return out


def make_prompt(parts, sentences, all_segs, targets, currency="KRW"):
    unit = "원" if currency == "KRW" else " " + currency
    seg_list = "\n".join(f"- {n} (매출 {r:,}{unit})" if r is not None else f"- {n}" for _, n, r, _ in all_segs)
    tgt = "\n".join(f"- segment_id={t['segment_id']}: {t['segment_name']}" for t in targets)
    text = "\n\n".join(f"[{k}]\n" + ("\n".join(f"[{i}] {s}" for i, (p, s) in enumerate(sentences, 1) if p == k) or "없음") for k in parts)
    return (f"회사: {targets[0]['company_name']}\n회사의 사업부 목록:\n{seg_list}\n\n테마를 고를 사업부:\n{tgt}\n\n보고서 글:\n{text}\n\n"
            "사업부별 메인 테마와 근거 번호, 이유를 답하라. 애매한 경우 근거가 있는 서브테마만 0~2개 추가하라. "
            "사업부 이름이 글에 그대로 없으면 같은 뜻의 표현을 찾아 이어라.")


def check(ans, sentences):
    """테마가 목록에 있고 근거 번호의 문장이 있으면 "통과". 근거는 '기타'만 비울 수 있다."""
    if ans["theme"] not in THEMES:
        return "테마가 목록 밖"
    if ans["evidence"] == 0:
        return "통과" if ans["theme"] == ETC else "근거 없음"
    return "통과" if 1 <= ans["evidence"] <= len(sentences) else "없는 문장 번호"


def secondary(ans, sentences):
    """검증 실패한 보조 후보만 제외한다. 메인 판정에는 영향을 주지 않는다."""
    if ans["theme"] == ETC or check(ans, sentences) != "통과":
        return []
    seen = {ans["theme"], ETC}
    out = []
    for sub in ans.get("sub_themes", []):
        name, idx = sub.get("theme"), sub.get("evidence")
        if (name not in THEMES or name in seen or type(idx) is not int
                or not 1 <= idx <= len(sentences) or not sub.get("reason", "").strip()):
            continue
        section, quote = sentences[idx - 1]
        out.append(dict(theme=name, reason=sub["reason"], evidence=idx, section=section, quote=quote))
        seen.add(name)
        if len(out) == 2:
            break
    return out


def is_other_label(name):
    # Match an explicit catch-all label, not e.g. 기타금융업 or 기타장비.
    return any(re.fullmatch(r'기타(?:사업부문|사업부|사업|부문|부|매출액?|제품|상품|서비스|수익|부문매출)?',
                            re.sub(r'\s+', '', part)) for part in name.split('/'))


def is_small(t, seglist):
    """매출 비율이 SMALL_SHARE 미만인지. 분모는 etf_purity.py와 같이 회사 매출과 사업부 매출 합 중 큰 값."""
    total = max(sum(v or 0 for _, _, v, _ in seglist), seglist[0][3] or 0)
    return total > 0 and float(t["segment_revenue"] or 0) < total * SMALL_SHARE


def resolve_answers(targets, reply, sentences):
    """Share main theme, evidence checks and fallback between CSV and pipeline JSON."""
    found = {s["segment_id"]: s for s in reply["segments"]}
    for target in targets:
        ans = found.get(target["segment_id"])
        if not ans or "theme" not in ans:
            yield target, dict(theme=ETC, relation="unknown", verdict="실패",
                               reason="AI 답에 사업부가 없음", evidence=None, subs=[])
            continue
        verdict = check(ans, sentences)
        direct = verdict == "통과" and ans["evidence"] > 0
        yield target, dict(theme=ans["theme"], relation="direct" if direct else "unknown",
                           verdict=verdict, reason=ans["reason"],
                           evidence=sentences[ans["evidence"] - 1] if direct else None,
                           subs=secondary(ans, sentences))


def match_frozen(company, parts, ask):
    """Match a complete, weighted DART company without CSV, DB or report caches."""
    rows = company["items"]
    sentences = split_sentences(parts)
    targets, results = [], {}
    for row in rows:
        sid = row["segment_id"]
        if row["kind"] == "unallocated":
            results[sid] = dict(theme=None, status="unallocated", reason="미분류 잔여")
        elif is_other_label(row["segment_name"]) or (row["kind"] == "parent" and row["weight"] < SMALL_SHARE):
            reason = "공시 항목명 기준 기타 고정" if is_other_label(row["segment_name"]) else "전사 비중 1% 미만"
            results[sid] = dict(theme=ETC, status="fixed", reason=reason)
        else:
            targets.append(dict(row, company_name=company["company"]))
    if targets:
        segs = [(r["segment_id"], r["segment_name"], r["segment_revenue"], company["total"])
                for r in rows if r["kind"] != "unallocated"]
        reply = {"segments": []}
        if sentences:
            prompt = make_prompt(parts, sentences, segs, targets, company["currency"])
            reply = ask(prompt)
        for target, item in resolve_answers(targets, reply, sentences):
            status = "matched" if item["relation"] == "direct" else "unknown"
            results[target["segment_id"]] = dict(item, status=status)
    return [dict(row, **results[row["segment_id"]]) for row in rows]


def run(sample, model, limit, dry):
    """사업부 CSV의 앞 limit개를 회사별로 묶어 처리하고 결과 파일을 남긴다."""
    rows = list(csv.DictReader(open(sample, encoding="utf-8-sig")))[:limit]
    by_co = defaultdict(list)
    for r in rows:
        by_co[(r["company_code"], r["period"])].append(r)
    segs = company_segments({c for c, _ in by_co})
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    version = f"agent2-theme{len(THEMES)}-sub2-{model}"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_csv = OUT_DIR / f"{stamp}_{model}_{Path(sample).stem}_{len(rows)}.csv"
    log_f = open(out_csv.with_suffix(".jsonl"), "w", encoding="utf-8")
    log = lambda e: log_f.write(json.dumps(e, ensure_ascii=False) + "\n")
    budget, results, saved = Budget(), [], 0
    csv_f = open(out_csv, "w", encoding="utf-8-sig", newline="")
    w = csv.DictWriter(csv_f, fieldnames=list(result(rows[0], ETC, "", "", "", "", version, "")))
    w.writeheader()

    def save():
        nonlocal saved
        w.writerows(results[saved:])
        saved = len(results)
        csv_f.flush()
        log_f.flush()

    try:
        for (code, period), targets in by_co.items():
            save()  # 중간에 멈춰도 앞 회사까지의 결과가 남는다
            path = PARTS_DIR / f"{code}_{period}.json"
            if not path.exists():
                results += [failed(t, "보고서 없음", version) for t in targets]
                continue
            rep = json.loads(path.read_text(encoding="utf-8"))
            parts, rno = rep["parts"], rep["rcept_no"]
            sentences = split_sentences(parts)
            seglist = segs.get((code, period), [])
            allowed = {str(s[0]): s for s in seglist}
            if any(t["segment_id"] not in allowed for t in targets):
                results += [failed(t, "DART 사업부 ID 확인 필요", version, rno) for t in targets]
                continue
            targets = [dict(t, segment_name=allowed[t["segment_id"]][1],
                            segment_revenue=allowed[t["segment_id"]][2]) for t in targets]
            fixed = [t for t in targets if is_other_label(t['segment_name'])]
            results += [result(t, ETC, "direct", "공시 항목명 기준 기타 고정", "", "통과", version, rno) for t in fixed]
            targets = [t for t in targets if t not in fixed]
            small = [t for t in targets if is_small(t, seglist)]
            results += [result(t, ETC, "direct", "회사 매출의 1% 미만이라 판단하지 않고 기타로 둠", "", "통과", version, rno) for t in small]
            targets = [t for t in targets if t not in small]
            if not targets:
                continue
            prompt = make_prompt(parts, sentences, seglist, targets)
            if dry:
                print(f"{code} {period} 사업부 {len(seglist)}개, 넣을 글 {len(prompt):,}자")
                continue
            try:
                reply = call_json(model, SYSTEM, prompt, SCHEMA, budget, log, company=code, rcept_no=rno)
            except CallFailed as e:
                results += [failed(t, str(e), version, rno) for t in targets]
                continue
            for target, item in resolve_answers(targets, reply, sentences):
                evidence = "\n".join(item["evidence"] or ())
                results.append(result(target, item["theme"], item["relation"], item["reason"],
                                      evidence, item["verdict"], version, rno, item["subs"]))
    except BudgetExceeded as e:
        print(f"멈춤: {e}")
        log({"stop": str(e)})
        done = {r["segment_id"] for r in results}
        results += [failed(t, f"한도로 멈춤({e})", version) for t in rows if t["segment_id"] not in done]
    finally:
        save()
        csv_f.close()
        log_f.close()

    if dry:
        out_csv.unlink()
        out_csv.with_suffix(".jsonl").unlink()
        return
    print(f"사업부 {len({r['segment_id'] for r in results})}/{len(rows)}개, 결과 {len(results)}줄, 호출 {budget.calls}번, 비용 ${budget.cost:.4f}")
    print(f"결과: {out_csv}")


def result(t, theme, rel, reason, evidence, verdict, version, rno, subs=()):
    """결과 CSV 한 줄."""
    return {
        # segment_themes 표의 칸
        "segment_id": t["segment_id"], "theme_name": theme, "relation": rel,
        "reason": reason if verdict == "통과" else f"{verdict}: {reason}",
        "evidence": f"DART {rno} {evidence}" if evidence else f"DART {rno}", "model_version": version,
        # 확인용 칸
        "검사": verdict, "rcept_no": rno,
        "company_name": t["company_name"], "segment_name": t["segment_name"],
        "sub_theme_1": subs[0]["theme"] if subs else "",
        "sub_theme_2": subs[1]["theme"] if len(subs) > 1 else "",
        "sub_evidence": json.dumps(subs, ensure_ascii=False),
    }


def failed(t, why, version, rno=""):
    return result(t, ETC, "unknown", why, "", "실패", version, rno)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("sample")
    ap.add_argument("--model", required=True, choices=["gpt-6-luna"])
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    run(a.sample, a.model, a.limit, a.dry_run)
