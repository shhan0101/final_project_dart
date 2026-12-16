from segment_only50 import classify,aligned
from types import SimpleNamespace

def test_product_title_overrides_generic_segment_header():
    assert classify('4. 부문정보 (1) 제품별 매출내역','부문 합계',['위고비'])=='product'
    assert classify('수익의 품목별 구분에 대한 공시','부문 부문합계',['DRAM'])=='product'
    assert classify('영업부문','영업부문 보고부문 제품과 용역',['타이어'])=='segment'
    assert classify('수익','제품과 용역',['기기'])=='product'

def test_misaligned_amount():
    t=SimpleNamespace(grid=[['a','b'],['c','d']],cells=dict(a='식품',b='소재',c='20',d='90'))
    assert aligned(t,'식품','c')
    assert not aligned(t,'식품','d')
