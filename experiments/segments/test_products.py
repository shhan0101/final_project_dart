import json
from types import SimpleNamespace
import collect as c


def test_theme_input_isolated(tmp_path,monkeypatch):
    import dotenv,openai
    monkeypatch.setattr(c,'BASE',tmp_path/'a'/'b')
    n='20261116000480'
    monkeypatch.setattr(c,'LEGACY_INPUT',tmp_path/'data/legacy_input')
    p=c.LEGACY_INPUT/n
    p.mkdir(parents=True)
    (p/(n+'.xml')).write_text('<TITLE AASSOCNOTE="D-0-2-0-0">사업</TITLE>AI 도입 연구개발'
        '<TABLE WIDTH="10"><TR><TH ROWSPAN="2">품목</TH><TH>매출액</TH></TR>'
        '<TR><TH>누적</TH></TR><TR><TD>세노바메이트</TD><TD>723316</TD></TR></TABLE>'
        '<TITLE AASSOCNOTE="D-0-3-0-0">주석</TITLE>',encoding='utf8')
    monkeypatch.setattr(dotenv,'dotenv_values',lambda _:dict(OPENAI_API_KEY='stub',THEME_MODEL='stub'))
    def parse(**kw):
        data=json.loads(kw['input'])
        assert data==dict(company='에스케이바이오팜',themes=['바이오/헬스케어'],
            segments=[dict(cell_id='a',segment='단일부문',products=['세노바메이트'])])
        return SimpleNamespace(output_parsed=c.CompanyThemes(segments=[c.Assignment(cell_id='a',matches=[])]))
    monkeypatch.setattr(openai,'OpenAI',lambda **kw:SimpleNamespace(responses=SimpleNamespace(parse=parse)))
    agent=c.openai_themes()
    result=agent(dict(company='에스케이바이오팜',receipt=n,segments=[dict(cell_id='a',segment='단일부문')],
                      themes=['바이오/헬스케어'],business='AI 도입 연구개발',metric='매출'))
    assert not result.segments[0].matches
