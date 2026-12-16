import sqlite3
from decimal import Decimal

import pytest
from pydantic import ValidationError

from collect import (BASE, Assignment, Match, Plan, choose, read_json, rule, store_matches,
                     table, verify)


def test_flat_and_agent_retry() -> None:
    t = table(9, '<TABLE><TR><TH>구분</TH><TH>A</TH><TH>B</TH><TH>계</TH></TR>'
              '<TR><TD>매출액</TD><TD>10</TD><TD>20</TD><TD>30</TD></TR></TABLE>',
              '영업부문 당분기 (단위: 천원)')
    plan = rule(t)
    assert plan
    assert verify(plan,t,Decimal(30000),'ifrs-full_Revenue')[1][2]==20000
    with pytest.raises(ValueError):
        verify(plan,t,Decimal(31000),'ifrs-full_Revenue')
    with pytest.raises(ValidationError):
        Plan.model_validate(dict(plan.model_dump(),amount=100))
    t.preceding=''
    calls=[]
    def picker(payload:dict)->Plan:
        calls.append(list(payload['open_questions']))
        return plan.model_copy(update={'total':'R2C2'}) if len(calls)==1 else plan
    assert choose({9:t},Decimal(30000),'ifrs-full_Revenue',None,picker)[2]=='live'
    assert len(calls)==2 and '중복' in calls[-1][-1]
    calls.clear()
    with pytest.raises(ValueError, match='누적 손익계산서와 불일치'):
        choose({9:t},Decimal(31000),'ifrs-full_Revenue',None,picker)
    assert len(calls)==3


def test_themes_and_partial() -> None:
    db=sqlite3.connect(':memory:')
    db.executescript((BASE/'schema.sql').read_text(encoding='utf8'))
    themes=read_json('themes.json')
    assert len(themes)==len(set(themes))==22
    db.executemany('insert into themes values (?)',[(t,) for t in themes])
    db.execute("insert into filings(receipt) values ('n')")
    db.execute("insert into segment_revenues(receipt,cell_id,amount_krw,status) values ('n','cell',125,'XML_ONLY')")
    m=Match(theme='통신',relation='partial',evidence='네트워크시스템',reason='혼합')
    for bad in [m.model_copy(update={'theme':'새로운테마'}),m.model_copy(update={'evidence':'미확인'})]:
        with pytest.raises(ValueError):
            store_matches(db,Assignment(cell_id='cell',matches=[bad]),'review','네트워크시스템')
    store_matches(db,Assignment(cell_id='cell',matches=[m]),'review','네트워크시스템')
    assert db.execute('select attributable_krw from theme_revenue').fetchone()==(None,)


def test_reject_wrong_period() -> None:
    t=table(1,'<TABLE><TR><TH>구분</TH><TH>A</TH><TH>합계</TH></TR>'
            '<TR><TD>매출액</TD><TE ACODE="ifrs-full_Revenue" ACONTEXT="CFY2026dTQQ_x">20</TE>'
            '<TD>20</TD></TR></TABLE>','당분기 (단위: 원)')
    with pytest.raises(ValueError,match='기간'):
        verify(rule(t),t,Decimal(20),'ifrs-full_Revenue')


def test_dartlab_vertical_excludes_previous_period() -> None:
    t=table(2,'''<TABLE>
    <TR><TH ROWSPAN="2">사업본부</TH><TH>당분기</TH><TH>전분기</TH></TR>
    <TR><TH>매출액</TH><TH>매출액</TH></TR>
    <TR><TD>A</TD><TD>3</TD><TD>7</TD></TR>
    <TR><TD>B</TD><TD>7</TD><TD>3</TD></TR>
    <TR><TD>합계</TD><TD>10</TD><TD>10</TD></TR></TABLE>''','단위: 원')
    plan,values,method=choose({2:t},Decimal(10),'ifrs-full_Revenue',None,None)
    assert method=='xml_rule' and plan.total=='R5C2'
    assert values==[('A','R3C2',3),('B','R4C2',7)]


def test_dartlab_xml_rejects_region() -> None:
    from collect import merged_rule
    for header in ('보고부문','지역'):
        t=table(1,f'''<TABLE>
        <TR><TH/><TH COLSPAN="2">{header}</TH><TH>조정사항</TH><TH>합계</TH></TR>
        <TR><TH/><TH>A</TH><TH>B</TH><TH>제거</TH><TH>합계</TH></TR>
        <TR><TD>영업수익</TD><TD>6</TD><TD>5</TD><TD>(1)</TD><TD>10</TD></TR>
        </TABLE>''','당분기 단위: 원')
        if header=='지역':
            assert merged_rule(t) is None
        else:
            assert verify(merged_rule(t),t,Decimal(10),'ifrs-full_Revenue')[0][2]==6


def test_dartlab_stage_priority() -> None:
    contexts=['CFY2026dTQA_ifrs-full_ConsolidatedMember_entity001_'+s+'MemberOfOperatingSegmentsMember'
              for s in ('First','Second')]
    contexts.append('CFY2026dTQA_ifrs-full_ConsolidatedMember')
    body=''.join(f'<TE ACODE="ifrs-full_Revenue" ACONTEXT="{c}">{v}</TE>'
                 for c,v in zip(contexts,[4,6,10]))
    t=table(1,'<TABLE><TR><TH>구분</TH><TH>A</TH><TH>B</TH><TH>합계</TH></TR>'
            '<TR><TD>매출액</TD>'+body+'</TR></TABLE>','당분기 단위: 원')
    for available,expected in [({contexts[0]:{4},contexts[1]:{6}},'xbrl'),({},'xml_rule')]:
        assert choose({1:t},Decimal(10),'ifrs-full_Revenue',None,None,available)[2]==expected
    for heading in ('주요 고객에 대한 정보','주요 제품 유형','부문별 영업 내용'):
        t=table(1,'<TABLE><TR><TH>구분</TH><TH>A</TH><TH>B</TH><TH>합계</TH></TR>'
                f'<TR><TD>{heading}</TD><TD>고객1</TD><TD>고객2</TD><TD></TD></TR>'
                '<TR><TD>매출액</TD>'+body+'</TR></TABLE>','당분기 단위: 원')
        _,values,_=choose({1:t},Decimal(10),'ifrs-full_Revenue',None,None,available)
        assert [v[0] for v in values]==['A','B']

