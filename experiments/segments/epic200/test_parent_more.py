from parent_more import balanced,body,repeated
from test_filing_first import grid

def test_footnote_required():
    t=grid([['구분','2026년 3분기'],['구분','매출액'],['구분','금액'],['투자부문','124'],['사업부문','376'],['계','500']])
    assert not list(body(t,'사업부문별','연결기준',500,'회사'))
    status,reason,roots=next(body(t,'사업부문별','별도재무제표기준',500,'회사'))
    assert status=='부문별 검산' and balanced(t,roots,500)
    assert not balanced(t,roots,600)

def test_cross_rows():
    t=grid([['','','','','','수익'],['','','','','','누적'],
            ['제품과용역','제품','부문','A','','10'],['제품과용역','제품','부문','B','','50'],
            ['제품과용역','제품','부문합계','부문합계','','60'],
            ['제품과용역','용역','부문','A','','40'],['제품과용역','용역','부문','B','','10'],
            ['제품과용역','용역','부문합계','부문합계','','50'],
            ['제품과용역합계','','','','','110']])
    t.attrs={row[-1]:dict(ACONTEXT='CFY2026dTQA_ifrs-full_SeparateMember_ifrs-full_SegmentsAxis',ACODE='ifrs-full_Revenue') for row in t.grid}
    assert [x['krw'] for x in repeated(t,110)]==[50,60]
    t.cells[t.grid[4][-1]]='59'
    assert not repeated(t,110)
