import pytest
from revenue_agent50 import submit
from score_tools50 import guard

def example():
    rows=[dict(name=n,krw=50,cells=[k],label_cell='L'+k) for n,k in [('가','1'),('나','2')]]
    return dict(total=100,single='',plans=[dict(eligible=False,roots=rows,adj=[],delta=0,context='품목별 구분',headers=[])])

def test_scope():
    d=example()
    with pytest.raises(ValueError):submit(d,dict(kind='segment',id=1))
    with pytest.raises(ValueError):submit(d,dict(kind='single',id=0))
    with pytest.raises(ValueError):submit(d,dict(kind='product',id=2))
    assert guard(d,dict(kind='review',id=0))[:2]==('product',1)
    d['single']='단일 보고부문'
    assert guard(d,dict(kind='product',id=1))[0]=='single'

def test_cells():
    d=example()
    a=dict(kind='product',id=1)
    assert len(submit(d,a))==2
    d['plans'][0]['roots'][0]['cells']=['2']
    with pytest.raises(ValueError):submit(d,a)
    d=example()
    d['total']=110
    with pytest.raises(ValueError):submit(d,a)
