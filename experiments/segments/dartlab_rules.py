"""Selected DartLab 0.12.0 functions, Copyright 2026 eddmpython.
Apache-2.0. See research/dartlab/LICENSE and research/dartlab/NOTICE.
https://github.com/eddmpython/dartlab
Modified packaging: isolated dependency-free helpers with stdlib imports.
"""
import re

# providers/dart/panel/cell.py:260-290
_SEG_TOKEN_RE = re.compile(r"entity\d+_([A-Za-z0-9]+?)Member", re.I)
_SEG_FLAT_RE = re.compile(r"entity\d+_([A-Za-z0-9]+?)MemberOfOperatingSegmentsMember", re.I)


def _segNameFromAxis(axisPath: str | None) -> str | None:
    """NT_D871100 axisPath → 영업부문 멤버 토큰. ``OperatingSegmentsMember`` 하위 멤버만.

    두 XBRL 인코딩 형식 지원:
    - 파이프 접미사: ``...|OperatingSegmentsMember|entity00126380_DxDivisionMemberOf...`` →
      ``"DxDivision"`` (삼성전자류).
    - 평탄화(flattened): ``...|entity00356361_LgEnergySolutionLtdMemberOfOperatingSegmentsMemberOf...``
      → ``"LgEnergySolutionLtd"`` (LG화학류 . 옛 코드가 파이프 접미사만 인식해 0부문으로 떨군 회귀).
    조정행(``ReconcilingItems``)·총계(단독 ``ConsolidatedMember``)·부문축 없는 단일축 = None.
    """
    if not axisPath or "OperatingSegmentsMember" not in axisPath:
        return None
    if "ReconcilingItems" in axisPath:
        return None
    last = axisPath.split("|")[-1]
    # 부문 멤버는 반드시 entity 접두 토큰. 롤업 총계행(``...|OperatingSegmentsMember``)
    # 처럼 entity 접두가 없으면 None (옛 ``re.sub`` 폴백이 "OperatingSegments" 를
    # 허위 부문으로 잡던 회귀 차단).
    m = _SEG_FLAT_RE.search(last) or _SEG_TOKEN_RE.search(last)
    return m.group(1) if m else None


def _isRevenueLabel(label: str) -> bool:
    """부문 주석 행 label 이 '매출/수익' 행인가 (이익·원가·비용·자산·부채 행 제외)."""
    return ("매출" in label or "수익" in label) and not any(
        k in label for k in ("이익", "원가", "비용", "자산", "부채")
    )

# providers/dart/panel/text.py:248-296
def _expandGrid(rowCells: list[list[tuple[str, int, int]]]) -> list[list[str]]:
    """span 보존 셀 → 직사각 격자(rowspan 아래 forward-fill·colspan 오른쪽 채움).

    표준 HTML 표 격자 알고리즘: 열을 왼→오 순회하며 이전 행 rowspan 점유 열은 그 값으로 채우고,
    아니면 다음 셀을 colspan 만큼 펼친다. 모든 행을 최대 폭으로 패딩. DART 사업보고서 표의 병합셀
    (부문 ROWSPAN·COLSPAN)로 후속 행이 헤더보다 짧아지던 셀 밀림(ragged)을 제거.

    Args:
        rowCells: ``_parseTableCells`` 출력 (행별 (text, rowspan, colspan)).

    Returns:
        직사각 격자 (모든 행 동일 열 수).

    Raises:
        없음.

    Example:
        >>> _expandGrid([[("CE", 2, 2), ("A", 1, 1)], [("B", 1, 1)]])
        [['CE', 'CE', 'A'], ['CE', 'CE', 'B']]
    """
    active: dict[int, list] = {}  # col -> [remainingRows, text]
    out: list[list[str]] = []
    for cells in rowCells:
        rowArr: list[str] = []
        col = 0
        for text, rspan, cspan in cells:
            while col in active:
                rowArr.append(active[col][1])
                active[col][0] -= 1
                if active[col][0] <= 0:
                    del active[col]
                col += 1
            for _ in range(cspan):
                rowArr.append(text)
                if rspan > 1:
                    active[col] = [rspan - 1, text]
                col += 1
        while active and max(active) >= col:
            if col in active:
                rowArr.append(active[col][1])
                active[col][0] -= 1
                if active[col][0] <= 0:
                    del active[col]
            else:
                rowArr.append("")
            col += 1
        out.append(rowArr)
    width = max((len(r) for r in out), default=0)
    return [r + [""] * (width - len(r)) for r in out]
