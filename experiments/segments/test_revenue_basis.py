import pytest
from collect import table
from revenue_basis import select_split, weights


def build(rows):
    raw='<TABLE>'+''.join('<TR>'+''.join(f'<TD>{x}</TD>' for x in row)+'</TR>' for row in rows)+'</TABLE>'
    return table(1,raw,'영업부문 당분기 (단위: 원)')


def record(key,value,basis,status='XML_ONLY'):
    return (key,'r',key,basis,'',1,value,None,None,status)


@pytest.mark.parametrize('vertical',[True,False])
def test_internal_subtraction(vertical):
    grid=[['구분','A','B','합계'],['총매출','100','50','150'],['내부매출','20','0','20']]
    t=build(zip(*grid) if vertical else grid)
    _,chosen,parts,basis=select_split({1:t},130)
    output=weights([record(k,v,basis) for _,k,v in chosen],parts)
    assert output[0][1:4]==(100,20,80)
    assert output[1][1:4]==(50,0,50)
    assert output[0][5:]==('CALCULATED_EXTERNAL',80,130,80/130)
    assert not select_split({1:t},127)


def test_direct_external_and_grant():
    t=build([['구분','A','B','합계'],['총매출','100','50','150'],['내부매출','20','0','20'],
             ['외부고객으로부터의 수익','75','50','125'],['정부보조금으로부터의 수익','5','','5']])
    _,chosen,parts,basis=select_split({1:t},130)
    output=weights([record(k,v,basis) for _,k,v in chosen],parts)
    assert output[0][1:4]==(100,20,75)
    assert output[0][5:]==('EXTERNAL',75,125,.6)


@pytest.mark.parametrize('basis,mode',[('reported','UNKNOWN'),('including_intersegment','GROSS')])
def test_no_allocation(basis,mode):
    a,b=weights([record('a',100,basis),record('b',50,basis)],{})
    assert a[2:4]==(None,None)
    assert a[5:]==(mode,100,150,2/3)
    assert b[-1]==1/3
    assert weights([record('a',0,basis)],{})[0][-1] is None
    assert weights([record('a',100,basis),record('b',50,basis,'UNVERIFIED')],{})[0][-1] is None

