from types import SimpleNamespace
import pytest
from loop_reader import Filing

def fixture():
    f=Filing.__new__(Filing)
    f.idx=[[1,2,3,'본문']]
    f.shown={(1,'R1C1'),(1,'R1C2')}
    f.target=100000000;f.singles=[]
    f.cache={1:SimpleNamespace(cells={'R1C1':'화장품','R1C2':'100'},attrs={},scale=1000000)}
    return f,dict(kind='parent',rows=[dict(label='화장품',cells=['T1:R1C2'],adjustment=False)])
def test_one_parent_is_not_single():
    f,a=fixture()
    assert f.validate(a)[0]['krw']==f.target
    for kind in ('single','segment'):
        with pytest.raises(ValueError):f.validate(dict(a,kind=kind))
def test_scope_and_identity():
    f,a=fixture()
    f.idx[0][3]='연결주석'
    with pytest.raises(ValueError):f.validate(a)
    f.idx[0][3]='별도주석'
    f.cache[1].attrs['R1C2']={'ACONTEXT':'PFY2025dTQA_SeparateMember'}
    with pytest.raises(ValueError):f.validate(a)
    f.cache[1].attrs.clear()
    a['rows'][0]['label']='허구'
    with pytest.raises(ValueError):f.validate(a)
def test_duplicate_or_unseen():
    f,a=fixture()
    with pytest.raises(ValueError):f.validate(dict(a,rows=a['rows']*2))
    f.shown.clear()
    with pytest.raises(ValueError):f.validate(a)
