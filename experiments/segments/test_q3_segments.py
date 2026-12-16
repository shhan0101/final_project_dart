from collect import table
from q3_segments import PREFIX, aligned_segments


def example():
    t=table(7,'<TABLE><TR><TH>부문</TH><TH>화학</TH><TH>기타</TH></TR>'
            '<TR><TD>순매출액</TD><TD>120</TD><TD>80</TD></TR></TABLE>',
            '영업부문 당분기 (단위: 천원)')
    for key,member in [('R2C2','entity123_ChemicalMember'),('R2C3','ifrs-full_AllOtherSegmentsMember')]:
        t.attrs[key]=dict(ACODE='ifrs-full_Revenue',ANEGATED='N',ADECIMAL='-3',
                          ACONTEXT=PREFIX+'_ifrs-full_SegmentsAxis_'+member)
    return t


def test_q3_current_period_and_reconciliation():
    t=example()
    _,rows,_,basis=aligned_segments({7:t},200000)
    assert basis=='net' and rows==[('화학','R2C2',120000),('기타','R2C3',80000)]
    assert not aligned_segments({7:t},201000)
    t.attrs['R2C3']['ACONTEXT']=PREFIX.replace('dTQA','dTQ')+'_ifrs-full_SegmentsAxis_ifrs-full_AllOtherSegmentsMember'
    assert not aligned_segments({7:t},200000)


def test_q3_ambiguous_and_geographical():
    t=example()
    other=example()
    other.cells['R1C2']='소재'
    assert not aligned_segments({7:t,8:other},200000)
    t.attrs['R2C2']['ACONTEXT']+='_GeographicalAreasAxis'
    assert not aligned_segments({7:t},200000)
