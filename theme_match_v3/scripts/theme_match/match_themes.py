"""Team V3 rules with direct DART input and no database or CSV dependencies."""
import json
import re
from pathlib import Path

from .llm import BudgetExceeded

SMALL_SHARE = 0.01  # 회사 매출에서 이 비율보다 작은 사업부는 AI 없이 '기타'
UNCLASSIFIED = ("전사 미분류", "미분류 잔여")  # 매출 추출에서 나누지 못한 몫. AI 없이 unknown
ETC = "기타"
# 메인 테마를 고른 단계 → status. estimated는 맨 먼저 적힌 물건으로 고른 것이다(5단계).
STEPS = {1: "matched", 2: "matched", 3: "matched", 4: "matched", 5: "estimated", 6: "unknown"}
THEMES = {t["name"]: t for t in json.loads(Path(__file__).with_name("themes31.json").read_text(encoding="utf-8"))["themes"]}

THEME_LIST = "\n".join(f"- {n}: {t['definition']}. 예시: {t['desc']}. 경계: {t['boundary']}" for n, t in THEMES.items())

# AI에게 보내는 지시문. 테마별 정의·예시·경계는 themes31.json에서 고친다.
SYSTEM = f"""너는 한국 상장사 정기보고서를 읽고 사업부마다 무엇을 파는지 보고 테마 하나를 고른다. 주어진 글만 보고 판단한다.

[기본]
- 이 사업부가 무엇을 팔아 매출을 내는지로 테마를 정한다.
- 무엇을 파는지 알면 메인 테마를 반드시 하나 고른다. 보고서에 적힌 물건만 보고, "등"에 가려진 물건은 추측하지 않는다.
- 사다 파는 사업은 파는 물건의 테마로 본다. 백화점·마트·편의점·면세점처럼 여러 물건을 파는 곳은 소비재/유통으로 본다.
- 물건을 빌려주는 사업은 빌려준 물건의 테마로 본다. 렌터카는 운송, 부동산 임대는 기타다.

[물건마다 테마 붙이기]
적힌 물건마다 테마를 하나씩 붙인다. 두 테마에 모두 맞으면 아래 순서로 보고 처음 맞는 단계의 테마를 붙인다. 쓰는 곳은 보고서에 적혀 있을 때만 인정한다.
1) 군용 무기·장비와 그 부품은 방산, 원전용으로 만든 것은 원자력이다.
2) 경계에 그 제품이 적혀 있으면 그대로 따른다.
3) 반도체 칩, 충전 배터리, 연료전지, 로봇은 어디에 쓰이든 그 제품의 테마다.
4) 한 산업에 쓰려고 만든 부품·소재·장비·소프트웨어는 그 산업의 테마다.
5) 나머지는 제품 자체의 테마다.

[메인 테마를 고르는 순서]
위에서부터 보고 처음 맞는 단계에서 멈춘다. step에는 멈춘 단계의 번호를 적는다.
1) 물건이 하나이거나 물건의 테마가 모두 같으면 그 테마.
2) 매출 금액이나 비중으로 가장 큰 테마를 알 수 있으면 그 테마. "매출의 대부분" 같은 표현도 인정한다.
3) 보고서가 이 사업부의 주력·주된·중심 제품이라고 적은 물건의 테마가 하나면 그 테마.
4) 사업부 이름이나 설명이 적힌 물건 전부를 한 사업으로 부르고, 그 사업이 테마 하나의 정의에 맞으면 그 테마.
5) 모두 아니면 이 사업부의 물건 중 제품 표에 맨 먼저 적힌 물건의 테마. 제품 표에 없으면 글에 맨 먼저 적힌 물건으로 본다.
6) 무엇을 파는지 알 수 없을 때만 '{ETC}'.
물건 종류의 수, "주요 제품"이라는 제목, 수주잔고, 시장점유율, 성장 계획으로는 무엇이 가장 큰지 판단하지 않는다.

[서브 테마]
- theme은 메인 테마다. 주된 사업만으로 분류가 명확하면 sub_themes는 빈 배열이다.
- 한 금액에 메인과 테마가 다른 물건이 섞여 있거나, 경계가 애매하고 현재 매출에 관련된 다른 산업이 공시에서 확인될 때만 관련도순으로 서브테마를 최대 2개 기록한다.
- 각 서브테마에 근거 문장 번호와 이유를 따로 적는다. 메인과 중복하거나 기타를 서브로 쓰지 않는다.
- 근거 부족, 기타 또는 개발 계획만 있는 경우 sub_themes는 빈 배열이다. 서브테마로 매출을 나누지 않는다.

[근거]
- 지금 매출이 나온다는 문장만 근거로 쓴다. 추진·개발·계획 중이라는 문장은 근거가 아니다.
- 근거는 보고서 글의 문장 하나를 번호로 답한다. 원문에 없는 지식으로 판단하지 않는다.
- 메인의 근거는 그 단계에서 판단에 쓴 문장이다. 6단계일 때만 근거를 0으로 둔다.

[테마 목록]
정의에 맞는 테마를 고르고, 헷갈리면 경계를 따른다.
{THEME_LIST}"""


def obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


SCHEMA = obj({"segments": {"type": "array", "items": obj({
    "segment_id": {"type": "string"},
    "theme": {"type": "string", "enum": list(THEMES)},
    "step": {"type": "integer", "enum": list(STEPS)},
    "sub_themes": {"type": "array", "maxItems": 2, "items": obj({
        "theme": {"type": "string", "enum": [t for t in THEMES if t != ETC]},
        "evidence": {"type": "integer", "minimum": 1},
        "reason": {"type": "string"}})},
    "evidence": {"type": "integer"},
    "reason": {"type": "string"}})}})


def split_sentences(parts):
    """보고서 세 절 → [(절 이름, 문장)]. 문장 번호는 1부터 이 순서다."""
    return [(k, s) for k, v in parts.items() if v for line in v.split("\n") for s in re.split(r"(?<=다\.)\s+", line) if s]


def make_prompt(parts, sentences, all_segs, targets, currency="KRW"):
    won = {i: f", 매출 {int(w[0]):,}원 = {w[0] / 10**8:,.2f}억원" for i, _, _, _, *w in all_segs if w and w[0] is not None}
    if currency != "KRW":
        won = {i: f", 매출 {amount:,} {currency}" for i, _, _, _, amount in all_segs if amount is not None}
    seg_list = "\n".join(f"- {n} (매출 비중 {r:.1%}{won.get(i, '')})" for i, n, r, *_ in all_segs)
    tgt = "\n".join(f"- segment_id={t['segment_id']}: {t['segment_name']}{won.get(t['segment_id'], '')}" for t in targets)
    text = "\n\n".join(f"[{k}]\n" + ("\n".join(f"[{i}] {s}" for i, (p, s) in enumerate(sentences, 1) if p == k) or "없음") for k in parts)
    return (f"회사: {targets[0]['company_name']}\n회사의 사업부 목록:\n{seg_list}\n\n테마를 고를 사업부:\n{tgt}\n\n보고서 글:\n{text}\n\n"
            "사업부별 메인 테마와 고른 단계, 근거 번호, 이유를 답하라. 서브테마는 근거가 있을 때만 0~2개 추가하라. "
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


def match_frozen(company, parts, ask, *, dry=False):
    """Adapt the verified in-memory rows to V3's segment list and preserve source refs."""
    rows = company["items"]
    sentences = split_sentences(parts)
    seglist = [(r["segment_id"], r["segment_name"], r["weight"], company["receipt"],
                r["segment_revenue"]) for r in rows]
    targets, results = [], {}
    for row in rows:
        sid = row["segment_id"]
        if row["kind"] == "unallocated" or row["segment_name"].endswith(UNCLASSIFIED):
            results[sid] = dict(theme=ETC, status="unallocated", relation="unknown",
                                verdict="실패", reason="매출 추출에서 나누지 못한 몫", evidence=None, subs=[])
        elif row["weight"] < SMALL_SHARE:
            results[sid] = dict(theme=ETC, status="fixed", relation="direct", verdict="통과",
                                reason="회사 매출의 1% 미만이라 판단하지 않고 기타로 둠", evidence=None, subs=[])
        else:
            targets.append(dict(row, company_name=company["company"]))

    def request(batch):
        prompt = make_prompt(parts, sentences, seglist, batch, company["currency"])
        if company.get("method") == "finance_single":
            prompt = ("사업부별 수익이 확인되지 않은 금융사다. 100%는 기업 전체를 한 항목으로 묶은 비중이다. "
                      "공시에서 현재 주력 사업을 확인해 기업 전체의 대표 테마를 선택한다.\n" + prompt)
        return {s["segment_id"]: s for s in ask(prompt)["segments"]}

    found = {}
    failure = "AI 답에 사업부가 없음" if sentences else "보고서 근거 없음"
    if targets and sentences:
        found = request(targets)
        missing = [t for t in targets if t["segment_id"] not in found]
        if missing and not dry:
            try:
                again = request(missing)
                ids = {t["segment_id"] for t in missing}
                found.update({k: v for k, v in again.items() if k in ids})
            except BudgetExceeded as exc:
                failure = str(exc)

    for t in targets:
        sid = t["segment_id"]
        ans = found.get(sid)
        if not ans:
            results[sid] = dict(theme=ETC, status="unknown", relation="unknown",
                                verdict="실패", reason=failure, evidence=None, subs=[])
            continue
        verdict = check(ans, sentences)
        cited = verdict == "통과" and ans["evidence"] > 0
        status = STEPS[ans["step"]] if cited else "unknown"
        results[sid] = dict(theme=ans["theme"], status=status, step=ans.get("step"),
                            relation="unknown" if status == "unknown" else "direct", verdict=verdict,
                            reason=ans["reason"], subs=secondary(ans, sentences),
                            evidence=sentences[ans["evidence"] - 1] if cited else None)
    return [dict(row, **results[row["segment_id"]]) for row in rows]
