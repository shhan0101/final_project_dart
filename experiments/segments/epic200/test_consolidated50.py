from consolidated_score50 import match
def test_matching():
    data=[dict(name='가전',krw=100000),dict(name='통신',krw=200000)]
    assert match(data,[('통신',200001),('가전',100000)],'')==('전 행 일치',2,True)
    assert match(data,[('통신',201000),('가전',100000)],'')[0]=='금액 차이 포함'
    assert match(data,[('통신',200000),('기계',100000)],'')==('분류·명칭 차이',1,True)
    assert match([],[],'')[0]=='비교 보류'
