"""ETF 하나의 사업부 목록을 뽑고, 테마 매칭 결과로 순도를 계산한다.

순도 = Σ ETF 비중 × 테마가 같은 항목의 매출 비중(financial.revenue_weights)

입력: 팀 DB, match_themes.py 결과 CSV(purity에서만)
출력: 01_data/processed/theme_eval/ 사업부 CSV 또는 회사별 순도 CSV
사용: python scripts/theme_match/etf_purity.py sample <ETF 코드> <기준일>
      python scripts/theme_match/etf_purity.py purity <ETF 코드> <기준일> <결과 CSV>
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

from team_db import connect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "01_data/processed/theme_eval"
KEYS = ("direct", "other", "unknown")
SQL = """select h.company_code, h.stock_name as company_name, h."weight%%" as weight, e.theme_groups as theme,
       r.period, r.id::text as segment_id, r.item_name as segment_name, r.revenue_ratio
from public.etf_holding h
join public.theme_etf e using (etf_code, base_date)
left join financial.revenue_weights r on r.company_code = h.company_code and r.period = '2026-09'
where h.etf_code = %s and h.base_date = %s
order by h."weight%%" desc, h.company_code, r.revenue_ratio desc, r.id"""


def load(etf, day):
    with connect() as c:
        cur = c.execute(SQL, (etf, day))
        names = [d.name for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]


def purity(rows, tags):
    """회사마다 ETF 비중을 KEYS와 uncovered로 나눈 값(%p). tags는 segment_id → KEYS 중 하나."""
    by = defaultdict(list)
    for r in rows:
        by[r["company_code"]].append(r)
    out = []
    for segs in by.values():
        first, w = segs[0], float(segs[0]["weight"])
        pp = dict.fromkeys(KEYS, 0.0)
        for s in segs:
            if s["segment_id"]:
                pp[tags[s["segment_id"]]] += w * float(s["revenue_ratio"])
        pp["uncovered"] = w - sum(pp.values())  # 매출 자료가 없는 몫
        out.append({"company_code": first["company_code"], "company_name": first["company_name"], "weight": w, **pp})
    return out


def parents(etf_theme):
    """ETF 테마 이름 집합. "AI|반도체" → {"AI", "반도체"}, "건설(기타)" → {"건설"}."""
    return set(etf_theme.replace("(기타)", "").split("|"))


def tags_run(rows, path):
    """segment_id → 사업부 테마가 ETF 테마와 같으면 direct, 다르면 other, 못 붙였으면 unknown."""
    got = {r["segment_id"]: r for r in csv.DictReader(open(path, encoding="utf-8-sig"))}

    def tag(r):
        x = got.get(r["segment_id"])
        if not x or x["relation"] == "unknown":
            return "unknown"
        return "direct" if x["theme_name"] in parents(r["theme"]) else "other"
    return {r["segment_id"]: tag(r) for r in rows if r["segment_id"]}


def write(path, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"저장: {path}")


def main(cmd, etf, day, run=None):
    rows = load(etf, day)
    if cmd == "sample":
        segs = [r for r in rows if r["segment_id"]]
        print(f"종목 {len({r['company_code'] for r in rows})}개, 사업부 {len(segs)}개, 매출 자료 없음:",
              [r["company_name"] for r in rows if not r["segment_id"]])
        write(OUT / f"sample_etf_{etf}_{day}.csv", segs)
        return
    res = purity(rows, tags_run(rows, run))
    t = {k: sum(r[k] for r in res) for k in (*KEYS, "uncovered")}
    print(f"순도 {t['direct']:.2f}%, 다른 테마 {t['other']:.2f}, 미확인 {t['unknown']:.2f}, 매출 자료 없음 {t['uncovered']:.2f}")
    out = [{**{k: n[k] for k in ("company_code", "company_name", "weight")},
            "순도": round(n["direct"], 4), "미확인": round(n["unknown"], 4)} for n in res]
    write(OUT / f"purity_{etf}_{Path(run).stem}.csv", out)


if __name__ == "__main__":
    main(*sys.argv[1:])
