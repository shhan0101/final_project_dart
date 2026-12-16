import luna50 as l


def test_basis_check():
    assert l.basis_check('net','including_intersegment') == 'mismatch'
    assert l.basis_check('gross','including_intersegment') == 'match'
    assert l.basis_check('single','reported') == 'review'
    assert l.basis_check('external',None) == 'missing'


def test_theme_validation_and_cache(tmp_path):
    calls=[]
    def stub(data):
        calls.append(data)
        link=l.c.Match(theme='통신',relation='partial',reason='망 장비',
                       evidence='통신 장비' if 'validation_error' in data else '없는 인용')
        return l.c.CompanyThemes(segments=[l.c.Assignment(cell_id='1',matches=[link])])
    data=dict(receipt='test',segments=[dict(cell_id='1')],themes=['통신'],business='통신 장비 생산')
    errors={}
    agent=l.validated_agent(l.cached(stub,l.c.CompanyThemes,tmp_path),errors)
    for _ in range(2):
        assert l.c.match_company(agent,data)['1'].matches[0].theme=='통신'
    assert len(calls)==2 and not errors
    data['business']='소프트웨어'
    assert not l.c.match_company(agent,data)['1'].matches
    assert errors['test']=='테마 응답 검증 실패'
