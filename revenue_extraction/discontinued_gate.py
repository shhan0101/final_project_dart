"""One terminal decision. All monetary inputs are signed, scaled filing cells."""
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Cell:
    ref: str
    amount: int
    scale: int
    role: str = "business"


def close(a, b):
    return abs(a.amount - b.amount) * 2 <= a.scale + b.scale


def decide(total, rows, evidence, proposals=(), *, already_applied=False):
    """Evidence must be collected before reconciliation. Never infer a value from a gap.

    'member' is a positive discontinued component already in the raw sum.
    'deduct' is an explicit signed revenue adjustment, held out of that sum.
    Proposals are (cell, inclusion proof) from the same filing/scope/period.
    """
    rows = tuple(rows)
    proposals = tuple(proposals)
    gap = sum(r.amount for r in rows) - total.amount
    precision = total.scale + sum(r.scale for r in rows)
    refs = {r.ref for r in rows}
    result = dict(before=gap, after=gap, twice_limit=precision, change=0,
                  applied=[], rows=list(map(asdict, rows)), total=asdict(total))

    def finish(action, reason):
        return dict(result, action=action, reason=reason)

    if (not any(r.role == "business" for r in rows) or len(refs) != len(rows)
            or total.ref in refs or any(r.scale <= 0 for r in (*rows, total))):
        return finish("hold", "셀 중복 또는 근거 오류")
    members = [r for r in rows if r.role == "member"]
    if abs(gap) * 2 <= precision:
        return finish("pass", "이미 일치, 추가 차감 없음")
    if already_applied or any(r.role == "applied" for r in rows):
        return finish("hold", "기반영 조정 재사용 금지")
    if gap < 0 or len(proposals) != 1:
        return finish("hold", "초과액 없음 또는 포함 근거가 유일하지 않음")
    cell, proof = proposals[0]
    if not proof or cell.scale <= 0 or cell.ref == total.ref:
        return finish("hold", "포함 근거 미확인")
    if cell.role == "member" and members == [cell] and cell.amount > 0:
        change, action = -cell.amount, "exclude"
        precision -= cell.scale
    elif (cell.role == "deduct" and cell.amount < 0
          and cell.ref not in refs and not members):
        change, action = cell.amount, "deduct"
        precision += cell.scale
    else:
        return finish("hold", "부호, 중복 또는 조정 유형 확인 필요")
    # Require a separately disclosed revenue figure. Its sign can differ in the
    # P&L note, but only the adjustment column can authorize a negative entry.
    if (not evidence or any(e.ref == cell.ref or e.role != "revenue"
                            or e.scale <= 0 or not e.amount
                            or abs(abs(e.amount) - abs(change)) * 2 > e.scale + cell.scale
                            for e in evidence)):
        return finish("hold", "독립 매출 근거 미확보 또는 상충")
    if 2 * abs(gap + change) > precision:
        return finish("hold", "공시 조정 후에도 검산 불일치")
    result.update(after=gap + change, twice_limit=precision, change=change,
                  applied=[asdict(cell)], proof=proof)
    return finish(action, "공시 근거 1회 반영")
