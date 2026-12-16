from types import SimpleNamespace
from split_score import monetary_table,stem
def test_mixed_units():
    t=SimpleNamespace(scale=0,preceding='단위 : 천C/S, 백만원)',grid=[[],['a','b','c','d'],['q','v','p','w']],cells={'a':'수량','b':'금액','c':'수량','d':'금액'})
    assert monetary_table(t,['T1:v']).scale==1000000
    assert not monetary_table(t,['T1:q']).scale
    assert not monetary_table(t,['T1:w']).scale
    assert t.scale==0
def test_segment_names():
    assert stem('주류사업부')==stem('주류부문')
    assert stem('음료사업부')!=stem('주류부문')
