import pytest
from pydantic import ValidationError
from verified_agent import Answer,packet
from verified_finish import refine_children,classify
from verified_tables import check
from test_filing_first import grid

def test_reject_partial_and_duplicate():
    a=dict(name='사업A',krw=600000000,cells=['T1:R1C2'])
    b=dict(name='사업B',krw=400000000,cells=['T1:R1C2'])
    assert not check([a,b],[],1000000000)
    with pytest.raises(ValueError):
        packet(dict(name='회사',target=1000000000,plans=[dict(roots=[a],bridges=[])]))
    b['cells']=['T1:R2C2']
    assert check([a,b],[],1000000000)

def test_model_cannot_supply_amount_or_unsupported_product():
    with pytest.raises(ValidationError):
        Answer(classes=[dict(plan=1,kind='product',krw=100)],links=[])
    p=dict(roots=[dict(name='소재',krw=500)],excerpt=['소재 / 필름'])
    classify(dict(plans=[p]),Answer(classes=[dict(plan=1,kind='product')],
        links=[dict(plan=1,root=1,evidence=1,item='가전',brands=[])]))
    assert p['links']==[] and p['roots'][0]['krw']==500

def test_merged_sales_type():
    t=grid([['매출유형','품 목','금액'],['상품','기초','30'],[None,'색조','20']])
    kids=[dict(cells=[f'T1:R{i}C3'],label_cell='T1:R2C1',children=[]) for i in [2,3]]
    refine_children(t,kids)
    assert [k['name'] for k in kids]==['기초','색조']
