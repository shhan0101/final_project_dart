import hashlib
import sqlite3
from pathlib import Path

import pytest
import collect as c


def test_one_company_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Fixture includes narrative beyond the previous 2,500-character cutoff.
    document = '<TITLE AASSOCNOTE="D-0-2-0-0">사업의 내용</TITLE>' + '가'*2600 + '원전 계측기'
    b = document.encode()
    monkeypatch.setattr(c, 'LEGACY_INPUT', tmp_path/'data/legacy_input')
    folder = c.LEGACY_INPUT/'123'
    folder.mkdir(parents=True)
    (folder/'123.xml').write_bytes(b)
    for name in ('themes.json','schema.sql'):
        (tmp_path/name).write_bytes((c.BASE/name).read_bytes())
    monkeypatch.setattr(c, 'BASE', tmp_path)
    monkeypatch.setattr(c, 'sample', [dict(name='표본',code='000000',receipt='123',
                                           sha256=hashlib.sha256(b).hexdigest())])
    monkeypatch.setattr(c, 'read_xbrl', lambda: ({}, {}))
    records = [(str(i),'123',name,'external','100',1,100,None,None,status,'agent','','')
               for i,(name,status) in enumerate([('원전','XML_ONLY'),('기타','XML_ONLY'),
                                                 ('반려','XBRL_MISMATCH')])]
    monkeypatch.setattr(c, 'extract', lambda *args: ('consolidated','매출',300,records,'live'))
    calls = []
    def agent(payload: dict) -> c.CompanyThemes:
        calls.append(payload)
        assert '원전 계측기' in payload['business']
        assert len(payload['themes']) == 22
        assert [r['cell_id'] for r in payload['segments']] == ['0','1']
        return c.CompanyThemes(segments=[
            c.Assignment(cell_id='0',
                      matches=[c.Match(theme='원자력',relation='direct',reason='원전용',evidence='원전 계측기')]),
            c.Assignment(cell_id='1',matches=[])])
    path=tmp_path/'test.sqlite'
    def execute(fn: c.ThemeAgent) -> None:
        c.run(path,tmp_path/'theme_decisions.json',fresh=True,theme_agent=fn)
    execute(agent)
    execute(agent)
    assert len(calls)==2
    with pytest.raises(ValueError,match='부문 ID'):
        execute(lambda payload: c.CompanyThemes(segments=[]))
    def invalid(payload:dict) -> c.CompanyThemes:
        result=agent(payload)
        result.segments[0].matches[0].evidence='없는 근거'
        return result
    with pytest.raises(ValueError,match='근거'):
        execute(invalid)
    with sqlite3.connect(path) as db:
        assert db.execute('select theme,attributable_krw from theme_revenue').fetchall()==[('원자력',100)]
        assert not db.execute("select 1 from sqlite_master where name='segment_profiles'").fetchone()
        assert sorted(db.execute('select stage from review_queue'))==[('theme',),('verify',)]
        assert db.execute('pragma foreign_key_check').fetchall()==[]



def test_matching_only() -> None:
    with pytest.raises(ValueError):
        c.CompanyThemes.model_validate({'segments':[{'cell_id':'0','matches':[],
                                                      'description':'기업 분석','products':[]}]})
