"""결과 CSV들을 팀 DB financial.segment_themes 형식의 CSV 하나로 합친다. DB에는 쓰지 않는다.

입력: match_themes.py 결과 CSV가 든 폴더
출력: 사업부마다 한 줄인 CSV
사용: python scripts/theme_match/db_rows.py <결과 폴더> <출력 CSV>
"""
import csv
import sys
from collections import Counter
from pathlib import Path

COLS = ["segment_id", "theme_name", "relation", "reason", "evidence", "model_version"]


def main(folder, out):
    rows = [r for f in sorted(Path(folder).glob("*_gpt-6-luna_*.csv")) for r in csv.DictReader(open(f, encoding="utf-8-sig"))]
    dup = [i for i, n in Counter(r["segment_id"] for r in rows).items() if n > 1]
    if dup:
        sys.exit(f"멈춤: 같은 사업부가 두 번 이상 나옴 {len(dup)}개 {dup[:5]}")
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print(f"사업부 {len(rows)}개, relation {dict(Counter(r['relation'] for r in rows))}, 검사 {dict(Counter(r['검사'] for r in rows))} → {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
