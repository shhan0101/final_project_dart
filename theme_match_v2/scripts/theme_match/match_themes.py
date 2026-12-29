"""사업부마다 메인 테마 하나와 근거가 있는 서브테마 최대 두 개를 기록한다.

회사마다 AI를 한 번 불러 사업부별 테마와 근거 문장 번호를 받고, 번호에 맞는 원문은 코드가 넣는다.

입력: 사업부 CSV, report_parts/*.json, 팀 DB의 매출(financial.segment_revenues)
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
from team_db import connect

ROOT = Path(__file__).resolve().parents[2]
PARTS_DIR = ROOT / "01_data/processed/theme_eval/report_parts"
OUT_DIR = ROOT / "01_data/processed/theme_eval/runs"
SMALL_SHARE = 0.01  # 회사 매출에서 이 비율보다 작은 사업부는 AI 없이 '기타'
UNCLASSIFIED = ("전사 미분류", "미분류 잔여")  # 매출 추출에서 나누지 못한 몫. AI 없이 unknown
ETC = "기타"
THEMES = {t["name"]: t for t in json.loads(Path(__file__).with_name("themes31.json").read_text(encoding="utf-8"))["themes"]}

THEME_LIST = "\n".join(f"- {n}: {t['definition']}. 예시: {t['desc']}. 경계: {t['boundary']}" for n, t in THEMES.items())

# AI에게 보내는 지시문. 테마별 정의·예시·경계는 themes31.json에서 고친다.
SYSTEM = f"""너는 한국 상장사 정기보고서를 읽고 사업부마다 무엇을 파는지 보고 테마 하나를 고른다. 주어진 글만 보고 판단한다.

[기본]
- 이 사업부가 무엇을 팔아 매출을 내는지로 테마를 정한다.
- 여러 물건을 팔면 중심이 되는 물건의 테마 하나를 고른다.
- 사다 파는 사업은 파는 물건의 테마로 본다. 백화점·마트·편의점·면세점처럼 여러 물건을 파는 곳은 소비재/유통으로 본다.
- 물건을 빌려주는 사업은 빌려준 물건의 테마로 본다. 렌터카는 운송, 부동산 임대는 기타다.

[메인 테마를 고르는 순서]
먼저 매출이 가장 큰 중심 제품을 정하고, 그 제품만 아래 순서로 본다. 군용이나 원전용이 일부 섞인 정도면 1단계를 적용하지 않는다.
묶인 제품들의 테마가 서로 다르고 무엇이 가장 큰지 보고서에 없으면, 하나를 고르지 않고 '{ETC}'와 근거 0으로 둔다.
두 테마에 모두 맞으면 아래 순서로 보고 처음 맞는 단계의 테마를 메인으로 고른다. 쓰는 곳은 보고서에 적혀 있을 때만 인정한다.
1) 군용 무기·장비와 그 부품은 방산, 원전용으로 만든 것은 원자력이다.
2) 경계에 그 제품이 적혀 있으면 그대로 따른다.
3) 반도체 칩, 충전 배터리, 연료전지, 로봇은 어디에 쓰이든 그 제품의 테마다.
4) 한 산업에 쓰려고 만든 부품·소재·장비·소프트웨어는 그 산업의 테마다.
5) 나머지는 제품 자체의 테마다.

[서브 테마]
- theme은 메인 테마다. 주된 사업만으로 분류가 명확하면 sub_themes는 빈 배열이다.
- 경계가 애매하고 현재 매출에 관련된 다른 산업이 공시에서 확인될 때만 관련도순으로 서브테마를 최대 2개 기록한다.
- 각 서브테마에 근거 문장 번호와 이유를 따로 적는다. 메인과 중복하거나 기타를 서브로 쓰지 않는다.
- 근거 부족, 기타 또는 개발 계획만 있는 경우 sub_themes는 빈 배열이다. 서브테마로 매출을 나누지 않는다.

[근거]
- 지금 매출이 나온다는 문장만 근거로 쓴다. 추진·개발·계획 중이라는 문장은 근거가 아니다.
- 근거는 보고서 글의 문장 하나를 번호로 답한다. 원문에 없는 지식으로 판단하지 않는다.
- 무엇을 파는지 알 수 없으면 '{ETC}'를 고르고 근거는 0으로 둔다.

[테마 목록]
정의에 맞는 테마를 고르고, 헷갈리면 경계를 따른다.
{THEME_LIST}"""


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


def split_sentences(parts):
    """보고서 세 절 → [(절 이름, 문장)]. 문장 번호는 1부터 이 순서다."""
    return [(k, s) for k, v in parts.items() if v for line in v.split("\n") for s in re.split(r"(?<=다\.)\s+", line) if s]


def company_segments(codes, run_id):
    """(회사, 기간) → 사업부 목록 [id, 이름, 매출 비중, 접수번호, 매출 금액(원)]. 상위 사업부가 따로 있으면 이름은 "상위 > 항목".
    매출 추출 실행(run_id) 하나만 읽는다. 원화가 아닌 금액은 비운다."""
    if not run_id:
        raise SystemExit("멈춤: 사업부 CSV에 run_id가 없음")
    out = defaultdict(list)
    with connect() as c:
        rows = c.execute("""select s.company_code, e.period, s.segment_id,
                case when s.parent_name <> s.item_name then s.parent_name || ' > ' || s.item_name else s.item_name end,
                s.revenue_ratio, s.receipt_no, case when s.currency = 'KRW' then s.revenue end
            from financial.segment_revenues s join financial.extraction_runs e using (run_id)
            where s.run_id = %s and s.company_code = any(%s) order by s.revenue_ratio desc, s.segment_id""", (run_id, list(codes))).fetchall()
    for code, period, *seg in rows:
        out[(code, period)].append(seg)
    return out


def make_prompt(parts, sentences, all_segs, targets):
    won = {i: f", 매출 {int(w[0]):,}원 = {w[0] / 10**8:,.2f}억원" for i, _, _, _, *w in all_segs if w and w[0]}
    seg_list = "\n".join(f"- {n} (매출 비중 {r:.1%}{won.get(i, '')})" for i, n, r, *_ in all_segs)
    tgt = "\n".join(f"- segment_id={t['segment_id']}: {t['segment_name']}{won.get(t['segment_id'], '')}" for t in targets)
    text = "\n\n".join(f"[{k}]\n" + ("\n".join(f"[{i}] {s}" for i, (p, s) in enumerate(sentences, 1) if p == k) or "없음") for k in parts)
    return (f"회사: {targets[0]['company_name']}\n회사의 사업부 목록:\n{seg_list}\n\n테마를 고를 사업부:\n{tgt}\n\n보고서 글:\n{text}\n\n"
            "사업부별 메인 테마와 근거 번호, 이유를 답하라. 애매한 경우 근거가 있는 서브테마만 0~2개 추가하라. "
            "사업부 이름이 글에 그대로 없으면 같은 뜻의 표현을 찾아 이어라. "
            "매출 금액이 있으면 보고서 표에서 같은 금액의 행을 찾아 어느 사업인지 확인하라. 표의 단위는 다를 수 있다. "
            "같은 금액이 없으면 금액은 무시하고 이름과 설명으로 판단하라.")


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


def run(sample, model, limit, dry):
    """사업부 CSV의 앞 limit개를 회사별로 묶어 처리하고 결과 파일을 남긴다."""
    rows = list(csv.DictReader(open(sample, encoding="utf-8-sig")))[:limit]
    by_co = defaultdict(list)
    for r in rows:
        by_co[(r["company_code"], r["period"])].append(r)
    run_ids = {r.get("run_id") for r in rows}
    if len(run_ids) > 1:
        raise SystemExit("멈춤: 사업부 CSV에 run_id가 여러 개 있음")
    segs = company_segments({c for c, _ in by_co}, run_ids.pop())
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    version = f"agent2-theme31-def-sub2-won-{model}"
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
            allowed = {s[0]: s for s in seglist}
            if any(t["segment_id"] not in allowed for t in targets):
                results += [failed(t, "DART 사업부 ID 확인 필요", version, rno) for t in targets]
                continue
            if any(s[3] != rno for s in seglist):
                results += [failed(t, "매출 비중과 보고서의 접수번호가 다름", version, rno) for t in targets]
                continue
            targets = [dict(t, segment_name=allowed[t["segment_id"]][1]) for t in targets]
            unclassified = [t for t in targets if t["segment_name"].endswith(UNCLASSIFIED)]
            results += [failed(t, "매출 추출에서 나누지 못한 몫", version, rno) for t in unclassified]
            targets = [t for t in targets if t not in unclassified]
            small = [t for t in targets if float(allowed[t["segment_id"]][2]) < SMALL_SHARE]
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
            found = {s["segment_id"]: s for s in reply["segments"]}
            missing = [t for t in targets if t["segment_id"] not in found]
            if missing:  # 답에서 빠진 사업부만 한 번 더 묻는다. 그래도 없으면 아래에서 실패로 남는다
                ids = {t["segment_id"] for t in missing}
                log({"company": code, "missing": sorted(ids), "answered": [s["segment_id"] for s in reply["segments"]]})
                try:
                    again = call_json(model, SYSTEM, make_prompt(parts, sentences, seglist, missing), SCHEMA, budget, log, company=code, rcept_no=rno)
                    found.update({s["segment_id"]: s for s in again["segments"] if s["segment_id"] in ids})
                except CallFailed as e:
                    log({"company": code, "retry_failed": str(e)})
            for t in targets:
                ans = found.get(t["segment_id"])
                if not ans:
                    results.append(failed(t, "AI 답에 사업부가 없음", version, rno))
                    continue
                verdict = check(ans, sentences)
                found_evidence = verdict == "통과" and ans["evidence"] > 0
                evidence = "\n".join(sentences[ans["evidence"] - 1]) if found_evidence else ""
                results.append(result(t, ans["theme"], "direct" if found_evidence else "unknown", ans["reason"], evidence, verdict, version, rno, secondary(ans, sentences)))
    except BudgetExceeded as e:
        print(f"멈춤: {e}")
        log({"stop": str(e)})
        done = {(r["company_code"], r["segment_id"]) for r in results}
        results += [failed(t, f"한도로 멈춤({e})", version) for t in rows if (t["company_code"], t["segment_id"]) not in done]
    finally:
        save()
        csv_f.close()
        log_f.close()

    if dry:
        out_csv.unlink()
        out_csv.with_suffix(".jsonl").unlink()
        return
    print(f"사업부 {len({(r['company_code'], r['segment_id']) for r in results})}/{len(rows)}개, 결과 {len(results)}줄, 호출 {budget.calls}번, 비용 ${budget.cost:.4f}")
    print(f"결과: {out_csv}")


def result(t, theme, rel, reason, evidence, verdict, version, rno, subs=()):
    """결과 CSV 한 줄."""
    return {
        "run_id": t.get("run_id", ""), "company_code": t.get("company_code", ""),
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
