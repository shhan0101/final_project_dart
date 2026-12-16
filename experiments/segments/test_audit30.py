from decimal import Decimal
from audit30 import compare, sample, rows


def test_selection() -> None:
    assert len(set(r['receipt'] for r in sample)) == 30
    assert [r['name'] for r in sample[:3]] == ['삼성전자','우진','SK하이닉스']


def test_dx_perturbation() -> None:
    xml = Decimal('152731608000000')
    assert compare(xml, xml+500000, 1000000) == 'XBRL_MATCH'
    assert compare(xml, xml-500001, 1000000) == 'XBRL_MISMATCH'


def test_physical_column() -> None:
    cells = rows('<TR><TH/><TD>H&B</TD><TE ACODE="x">2</TE></TR>')
    assert cells[1,2][0] == 'H&B'
    assert cells[1,3] == ('2', {'ACODE':'x'})
