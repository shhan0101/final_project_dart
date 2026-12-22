"""DART-only decisions and independent reconciliation. All amounts in won."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path


def check(actual, target, percent):
    if target is None or target <= 0 or actual is None:
        return dict(status="비교 불가", expected=target, actual=actual, gap=None)
    gap = actual - target
    return dict(status="통과" if abs(gap)*100 < percent*target else "검토",
                expected=target, actual=actual, gap=gap)


def ledger(parents, rows, adjustments, reported):
    ids = {p["id"] for p in parents}
    if len(ids)!=len(parents) or ids!={r["parent"] for r in rows}:
        raise ValueError("missing or unexpected business")
    refs = [ref for r in rows for ref in r["ref"].split("+")]
    refs += [a["ref"] for a in adjustments if a["won"]]
    if len(refs)!=len(set(refs)):
        raise ValueError("duplicate revenue or adjustment")
    checks = []
    for p in parents:
        group = [r for r in rows if r["parent"]==p["id"]]
        split = len(group)>1 or group[0]["method"]=="재탐색 분리"
        result = check(sum(r["won"] for r in group), p["won"], 5)
        if not split and result["gap"]==0:
            result["status"]="상위액 유지"
        checks.append(dict(result, business=p["name"], basis=p.get("basis","공시 기준")))
    assigned = sum(r["won"] for r in rows)
    adj = sum(r["won"] for r in adjustments)
    return dict(parents=checks, assigned=assigned, adjustment=adj,
                adjustments=adjustments, net=assigned+adj,
                company=check(assigned+adj,reported,1))


def valid_tag(t):
    return type(t) is int and 1<=t<=30


def representative(candidates, preferred=None):
    # Do not rank by taxonomy number. An old, unranked reply is only provisional.
    tags = list(dict.fromkeys(t for t in candidates if valid_tag(t)))
    if valid_tag(preferred) and preferred!=30:
        tags = [preferred]+[t for t in tags if t!=preferred]
    if not tags:
        return 30, [], "혼합 매출 기타 배정"
    main = next((t for t in tags if t!=30),30)
    subs = [t for t in tags if t!=main]
    method = "대표테마" if preferred==main and main!=30 else "대표 추정"
    return main, subs, method if subs else "혼합 매출 기타 배정"


def encode(data):
    return json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()


def freeze(root, payload):
    body=encode(payload)
    key=sha256(body).hexdigest()
    path=Path(root)/key
    path.mkdir(parents=True,exist_ok=True)
    target=path/"frozen.json"
    if not target.exists():
        with target.open("xb") as f:
            f.write(body)
    read_frozen(path)
    return path


def read_frozen(path):
    path=Path(path)
    body=(path/"frozen.json").read_bytes()
    if sha256(body).hexdigest()!=path.name:
        raise ValueError("고정된 추출 결과 해시 불일치")
    return json.loads(body)
