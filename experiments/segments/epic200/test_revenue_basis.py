from verified_basis import split_rows
from test_filing_first import grid

def test_gross_adjustment():
    t=grid([['2026년 3분기','식품','물류','연결조정','조정후 금액'],
            ['총매출액','80','50','(30)','100'],
            ['내부매출액','(10)','(20)','30','-'],
            ['순매출액','70','30','-','100']])
    kind,rows=next(split_rows(t,100))
    assert kind=='gross_internal_net' and rows[0][1]['krw']==-10
    t.cells['R3C2']='(20)'
    assert not list(split_rows(t,100))

def test_grants():
    t=grid([['','','에너지','소재','합계'],
            ['매출액 및 기타수익','매출액 및 기타수익','80','20','100'],
            ['','외부고객으로부터의 수익','70','20','90'],
            ['','정부보조금 수익','10','0','10']])
    assert next(split_rows(t,100))[0]=='external_grant_total'
    t.cells['R4C3']='20'
    assert not list(split_rows(t,100))
