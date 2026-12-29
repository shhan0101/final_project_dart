"""DART 보고서 원문에서 사업의 개요, 주요 제품 및 서비스, 매출 및 수주상황 절을 잘라 낸다.

입력: 보고서 원문 XML
출력: 화면에 절마다 앞부분을 보여 준다(파일로 저장하지 않음)
사용: python scripts/theme_match/report_parts.py <document.xml>
"""
import html
import re
import sys

# 절 이름 → 목차 제목 패턴. 앞 패턴부터 찾고, 같은 패턴에 걸린 절이 여럿이면 이어 붙인다.
# 재무제표 주석은 제목이 회사마다 달라 쓰지 않는다.
PARTS = {
    "사업의 개요": [r"^\d+\.\s*(\([^)]*\))?\s*사업의 개요$"],
    "주요 제품 및 서비스": [r"^\d+\.\s*(\([^)]*\))?\s*주요 ?제품", r"^\d+\.\s*영업의 현황"],  # 금융사
    "매출 및 수주상황": [r"^\d+\.\s*(\([^)]*\))?\s*매출 ?(및|과) ?수주"],
}
TITLE = re.compile(r'<TITLE ATOC="Y"[^>]*>([^<]*)</TITLE>')


def to_text(xml):
    """태그를 지운 글. 표는 한 행을 한 줄로 두고 칸을 ' | '로 나눈다."""
    xml = re.sub(r"<TR\b.*?</TR>", lambda m: re.sub(r"</P>|\s+", " ", m.group()), xml, flags=re.S)
    s = re.sub(r"</T[DHE]>", " | ", xml)
    s = re.sub(r"</(TR|P|TITLE)>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    lines = (re.sub(r"[ \t\u00a0]+", " ", l).strip(" |") for l in s.splitlines())
    return "\n".join(l for l in lines if l)


def extract_parts(xml):
    """절 이름 → 글(제목부터 다음 목차 제목 앞까지). 못 찾은 절은 None."""
    titles = [(m.start(), m.group(1).strip()) for m in TITLE.finditer(xml)] + [(len(xml), "")]
    out = {}
    for name, pats in PARTS.items():
        out[name] = None
        for p in pats:
            hits = [i for i, (_, t) in enumerate(titles[:-1]) if re.search(p, t)]
            if hits:
                out[name] = "\n\n".join(to_text(xml[titles[i][0]:titles[i + 1][0]]) for i in hits)
                break
    return out


if __name__ == "__main__":
    parts = extract_parts(open(sys.argv[1], encoding="utf-8").read())
    for name, text in parts.items():
        print(f"== {name}: {'없음' if text is None else f'{len(text):,}자'}")
        print((text or "")[:600], "\n")
