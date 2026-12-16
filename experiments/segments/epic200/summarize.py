"""Offline report and usage ledger. No API calls."""
from collections import Counter
from contextlib import closing
from decimal import Decimal as D
from pathlib import Path
import argparse
import json
import sqlite3

from review_agent import Decision, prepare, validate
from reconcile import ROOT, OUT, read

ROUTES={"SOURCE":"에픽 자료·범위 한계","INCOMPLETE":"분기 부족","BASIS":"금액 기준 검토",
        "REVIEW":"별도 검산 필요","SCOPE":"분류 검토","RULE_MATCH":"규칙 근접","DART_TABLE":"공시 표 확인"}
CLOSE={"EXACT","NEAR"}


def estimate(usage: dict) -> D:
    details=usage["input_tokens_details"]
    writes=details["cache_write_tokens"]
    cached=details["cached_tokens"]
    normal=usage["input_tokens"]-writes-cached
    if normal<0:
        raise ValueError("invalid cache counts")
    return (normal*D(".10")+writes*D(".125")+cached*D(".01")+usage["output_tokens"]*D(".50"))/10**6


def describe(r: sqlite3.Row, packet: dict, amounts: dict, raw: dict) -> tuple:
    answer=raw.get("decision")
    if not answer:
        return "응답 미확정", [], [], "", ""
    decision=Decision.model_validate(answer)
    if packet["dart"]!=raw["dart"] or packet["epic"]!=raw["epic"]:
        return "입력 변경",[],[],"",""
    # A hallucinated product is dropped independently. Never rewrite a source quotation.
    text=packet["sources"].get(decision.evidence,"")
    products=[s for s in decision.products if s.strip() and s in text]
    try:
        checks=validate(decision.model_copy(update={"products":products}),packet,amounts)
    except ValueError as e:
        return str(e),[],[],"",""
    used=set()
    for item in checks:
        used.update(item["dart"]+item["epic"])
    complete=(bool(checks) and used==set(amounts) and not r["different"]
              and len(used)==r["unpaired"] and all(x["verdict"] in CLOSE for x in checks)
              and decision.scope in ("SAME","GROUP"))
    state="제안 전행 근접" if complete else "부분 제안" if checks else "검토 의견"
    return state,checks,products,decision.reason,decision.evidence+" — "+decision.quote


def summarize(folder: Path) -> None:
    with closing(sqlite3.connect(folder/"reconcile.sqlite")) as db:
        db.row_factory=sqlite3.Row
        period=db.execute("SELECT period FROM run").fetchone()[0]
        hashes={x["receipt"]:x["sha256"] for x in read(ROOT/"results"/period/"reports.csv")}
        db.execute("""CREATE TABLE IF NOT EXISTS agent_result (
            code TEXT PRIMARY KEY REFERENCES review(code), status TEXT, checks TEXT, products TEXT,
            reason TEXT, evidence TEXT, input_tokens INTEGER, cache_write_tokens INTEGER,
            cached_tokens INTEGER, output_tokens INTEGER, estimated_usd TEXT)""")
        log=[]
        detail=[]
        counts=Counter()
        totals=Counter()
        dollars=D(0)
        for r in db.execute("SELECT * FROM review ORDER BY code"):
            code=r["code"]
            file=folder/"agent"/(code+".json")
            state="호출 기록만 있음" if file.with_suffix(".started").exists() else "미호출"
            reason=evidence=""
            products=[]
            checks=[]
            usage=[None]*5
            if file.exists():
                raw=json.loads(file.read_text(encoding="utf8"))
                u=raw["usage"]
                if raw["model"]!="gpt-6-luna":
                    raise ValueError("추정 단가 확인 필요")
                cost=estimate(u)
                dollars+=cost
                usage=[u["input_tokens"],u["input_tokens_details"]["cache_write_tokens"],
                       u["input_tokens_details"]["cached_tokens"],u["output_tokens"],str(cost)]
                totals.update(dict(zip(["input","write","read","output"],usage[:4])))
                if raw["receipt"]!=r["receipt"]:
                    raise ValueError("사용량 원본 기간 불일치")
                packet,amounts=prepare(db,r,hashes[r["receipt"]],period)
                state,checks,products,reason,evidence=describe(r,packet,amounts,raw)
                for x in checks:
                    left=" + ".join(packet["dart"][i] for i in x["dart"])
                    right=" + ".join(packet["epic"][i] for i in x["epic"])
                    detail.append(f"| {r['company']} | {left} | {right} | {x['dart_krw']:,} | {x['epic_krw']:,} | {x['verdict']} |")
            counts[state]+=1
            db.execute("INSERT OR REPLACE INTO agent_result VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                       (code,state,json.dumps(checks,ensure_ascii=False),json.dumps(products,ensure_ascii=False),
                        reason,evidence,*usage))
            label="전행 근접" if r["all_close"] else "차이" if r["different"] else "부분 근접" if r["compared"] else "비교 불가"
            log.append(f"| {code} {r['company']} | {label} | {r['basis']} | {ROUTES[r['route']]} | {state} | "+reason.replace("|","/").replace("\n"," ")+" |")
        db.commit()
        if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("DB integrity")
        n,strict,dual=db.execute("SELECT count(*),sum(all_close),sum(all_close AND period_status='BALANCED') FROM review").fetchone()
        stats=Counter(x.split("|")[-2].strip() for x in detail)
        split=db.execute("""SELECT sum(different>0),sum(different=0 AND compared>0 AND NOT all_close),
                   sum(compared=0),sum(route='SOURCE'),sum(route='INCOMPLETE') FROM review""").fetchone()
        print(n,strict,dual,counts,stats,totals,dollars)
        intro=f"""# {period} 사업부 매출 검산 및 API 비용

{n}개사 중 코드로 전 행이 동일하거나 공시 후보의 0.1% 이내인 기업은 {strict}개사다. 이 중 {dual}개사는 해당 분기 에픽 합계 검산도 통과했다.
AI가 제안한 대응까지 포함할 때 추가로 전 행이 근접하는 기업은 {counts['제안 전행 근접']}개사다. 이들은 검토 후보이며 확정 데이터에 합치지 않았다.
공시의 사업 내용 표(BUSINESS)는 영업부문 주석과 구분한다. AI 설명은 검토 의견이며 인용문은 DB의 agent_result.evidence에서 확인한다.

| 코드 대조 결과 | 기업 수 |
|---|---:|
| 모든 행 근접 | {strict} |
| 연결한 행은 근접하나 일부 미대응 | {split[1]} |
| 허용 범위 초과 행 존재 | {split[0]} |
| 누적 금액 비교 불가 | {split[2]} |

에픽 자료·구분 한계 {split[3]}개사와 분기 부족 {split[4]}개사는 AI 매칭에서 제외했다. 공시 후보가 추가된 뒤 입력이 바뀐 {counts['입력 변경']}개사는 이전 제안을 반영하지 않았다.
AI는 {stats['EXACT']+stats['NEAR']+stats['DIFFERENT']}개 대응을 제안했다. 이 중 {stats['EXACT']}개가 동일하고 {stats['NEAR']}개가 근접했으며 {stats['DIFFERENT']}개는 허용 범위를 초과했다.
제품명은 해당 인용 출처에 실제 등장한 문자열만 남겼다. 이는 제품별 매출 또는 테마 매출 비중을 뜻하지 않는다.

## 비용

사용량 기록 {sum(counts.values())-counts['미호출']-counts['호출 기록만 있음']}건 기준 추정액은 **USD {dollars}**다. 호출 기록만 있는 {counts['호출 기록만 있음']}건의 비용은 미포함이다.
[OpenAI GPT-6 Luna 표준 요금](https://developers.openai.com/api/docs/models/gpt-6-luna)을 적용했다. 100만 토큰당 일반 입력 $0.10, 캐시 쓰기 $0.125, 캐시 읽기 $0.01, 출력 $0.50이다.
일반 입력 {totals['input']-totals['write']-totals['read']:,}, 캐시 쓰기 {totals['write']:,}, 캐시 읽기 {totals['read']:,}, 출력 {totals['output']:,}토큰이다. 추론 토큰은 출력에 포함한다. 실제 청구서와 다를 수 있다.

## AI 연결 제안의 금액 재검산

단위는 원이다. EXACT는 동일, NEAR는 0.1% 이내, DIFFERENT는 허용 범위 초과다. 일부 연결이 맞아도 나머지 행이 미대응이면 기업 전체 통과로 세지 않는다.

| 기업 | 공시 | 에픽 | 공시 금액 | 에픽 금액 | 결과 |
|---|---|---|---:|---:|---|"""
        heading="""## 기업별 결과

| 코드와 기업 | 규칙 | 공시 기준 | 검토 경로 | AI 결과 | 검토 의견 |
|---|---|---|---|---|---|"""
        (folder/"review.md").write_text("\n".join([intro,*detail,"",heading,*log]),encoding="utf8")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--folder",type=Path,default=OUT/"2026Q3")
    summarize(p.parse_args().folder)
