from datetime import date
from pathlib import Path
from zipfile import ZipFile

import pytest

from run import BASE, amount, compare, extract_facts, extract_xml, load_files, parse

START, END = date(2025, 1, 1), date(2025, 6, 30)


def test_demo() -> None:
    roots = load_files(BASE/"demo")
    cells, errors = extract_xml(roots[0], "demo")
    facts = extract_facts(roots, START, END)
    assert not errors
    assert cells[0].xml_krw == 85537782000
    assert [compare(c, facts)["comparison"] for c in cells] == ["MATCH", "MATCH", "MISMATCH", "NO_CANDIDATE"]
    assert compare(cells[2], facts)["diff_krw"] == 10000000
    assert not extract_facts(roots, date(2025, 4, 1), END)


def test_vertical() -> None:
    raw = """<DOCUMENT><TITLE>연결재무제표 주석</TITLE><P>영업부문 당기 (단위: 백만원)</P>
    <TABLE><TR><TH>부문</TH><TH>외부고객 수익</TH></TR>
    <TR><TD>A</TD><TD>10</TD></TR><TR><TD>계</TD><TD>10</TD></TR></TABLE></DOCUMENT>"""
    cells, _ = extract_xml(parse(raw.encode()), "123")
    assert cells[0].cell_id == "123:T1:R2C2"
    assert cells[0].xml_krw == 10000000


@pytest.mark.parametrize("old,new", [("연결재무제표", "재무제표"), ("당반기", "전반기"),
                                      ("131,443,836", "0"), ("당반기", "당분기 3개월")])
def test_reject(old: str, new: str) -> None:
    raw = (BASE/"demo/document.xml").read_text(encoding="utf8")
    assert not extract_xml(parse(raw.replace(old, new).encode()), "123")[0]


def test_amount() -> None:
    assert amount("(1,200)") == amount("△1,200") == -1200
    with pytest.raises(ValueError):
        amount("-")


def test_wrong_axis() -> None:
    raw = (BASE/"demo/sample.xbrl").read_bytes()
    for old, new in [(b"OperatingSegmentsAxis", b"ProductsAxis"), (b"ConsolidatedMember", b"SeparateMember")]:
        assert not extract_facts([parse(raw.replace(old, new))], START, END)


def test_zip(tmp_path: Path) -> None:
    with ZipFile(tmp_path/"report.zip", "w") as z:
        z.write(BASE/"demo/document.xml", "nested/report.xml")
    assert len(extract_xml(load_files(tmp_path)[0], "123")[0]) == 4

