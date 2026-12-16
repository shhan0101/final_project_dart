from epic_rules_v2 import pair, corrected


def test_former_label() -> None:
    assert pair("예시", ["택배"], ["O-NE(구 택배)"]) == [(0, "구명칭")]
    assert pair("예시", ["O-NE (구: 택배)"], ["택배"]) == [(0, "구명칭")]
    assert pair("예시", ["택배"], ["O-NE(택배 포함)"])[0][0] is None
    assert pair("예시", ["택배"], ["O-NE"])[0][0] is None


def test_collisions() -> None:
    assert all(i is None for i, _ in pair("예시", ["택배","O-NE"], ["O-NE(구 택배)"]))
    assert pair("예시", ["택배"], ["A(구 택배)", "B(구 택배)"])[0][0] is None
    assert pair("예시", ["기타"], ["A(구 기타)"])[0][0] is None


def test_external_requires_reconciliation() -> None:
    rows=[dict(amount_krw="100",xml=100,period_ok=True,basis="including_intersegment",scale=1,net_check=90),
          dict(amount_krw="50",xml=50,period_ok=True,basis="including_intersegment",scale=1,net_check=50)]
    assert corrected(rows,140)[1]==[90,50]
    assert corrected(rows,110)[1]==[100,50]
    del rows[1]["net_check"]
    assert corrected(rows,140)[1]==[100,50]
