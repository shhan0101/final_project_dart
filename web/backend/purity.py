"""Label-only preview. No writes to official classifications or extraction results."""
from decimal import Decimal
import json
import re
from pathlib import Path

TAXONOMY = Path(__file__).resolve().parents[2] / "theme_match_v3/scripts/theme_match/themes31.json"
GROUPS = {
    "금융": {"은행", "증권", "보험", "기타금융"},
    "소비재": {"화장품/뷰티", "식품/음료", "여행/레저", "소비재/유통"},
    "게임/미디어": {"게임", "미디어/엔터"},
    "화학/철강": {"에너지/화학", "철강/금속"},
    "건설(기타)": {"건설"}, "기계(기타)": {"기계"}, "운송(기타)": {"운송"},
}


def patterns():
    for entry in json.loads(TAXONOMY.read_text(encoding="utf8"))["themes"]:
        name = entry["name"]
        if name == "기타":
            continue
        terms = name.split("/") + entry["desc"].split(", ")
        # Generic descriptions and short acronyms can match unrelated businesses.
        terms = [t for t in terms if t not in {"관련 장비", "소재·부품·장비", "소재", "IT", "IB", "SI", "카드", "진단", "플랫폼"}]
        tokens = [r"(?<![A-Za-z])" + re.escape(t) + r"(?![A-Za-z])" if t.isascii()
                  else re.escape(t.replace(" ", "")) for t in terms]
        yield name, re.compile("|".join(tokens), re.I)


RULES = dict(patterns())


def classify(row):
    label = row["item"] or row["parent"] or ""
    if re.search("미분류|추정|보류", row["status"] or "") or re.search(r"기타(?!\s*금융)|잔여|미분류", label):
        return None
    text = re.sub(r"\s+", "", label + "|" + (row["parent"] or ""))
    matches = [name for name, pattern in RULES.items() if pattern.search(text)]
    return matches[0] if len(matches) == 1 else None


def estimate(themes, rows):
    groups = {t.strip() for t in (themes or "").split("|") if t.strip()}
    targets = set().union(*(GROUPS.get(t, {t}) for t in groups))
    valid = bool(rows and targets and targets <= RULES.keys())
    known = matched = missing = Decimal(0)
    for h in rows:
        weight, parts = h["weight"], h["sales"]
        h["contribution"] = None
        if weight is None or weight < 0:
            valid = False
            continue
        if (len({p["receipt"] for p in parts}) != 1
                or any(p["ratio"] is None or not 0 <= p["ratio"] <= 1 for p in parts)
                or abs(sum(p["ratio"] for p in parts) - 1) > Decimal("0.00001")):
            missing += weight
            continue
        classified = sum(p["ratio"] for p in parts if p["theme"])
        known += weight * classified
        missing += weight * max(0, 1 - classified)
        if classified:
            h["contribution"] = weight * sum(p["ratio"] for p in parts if p["theme"] in targets)
            matched += h["contribution"]
    return {"purity": matched if valid and known and (matched or not missing) and matched <= 100 else None,
            "unclassified": missing if valid else None}
