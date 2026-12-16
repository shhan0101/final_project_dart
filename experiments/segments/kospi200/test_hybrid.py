import asyncio
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

import hybrid as h


class Local:
    def __init__(self) -> None:
        self.calls=[]
    async def call_tool(self, name: str, args: dict) -> SimpleNamespace:
        self.calls.append((args['receipt'],name))
        data={'get_products':{'tables':['MLCC']},
              'get_business_overview':{'overview':'수동소자'},
              'get_segment_details':{'segment_descriptions':['AI서버 부품']},
              'get_sales_info':{'sales_orders':['전장용 납품']}}
        return SimpleNamespace(isError=False,structuredContent=data[name])


def firm(n: str) -> dict:
    return dict(receipt=n,company=n,code=n,segments=[dict(cell_id=n,segment='컴포넌트')])


def finish(n: str, evidence: str) -> h.Decision:
    return h.Decision(action='finish',segments=[dict(cell_id=n,matches=[
        dict(theme='AI',relation='indirect',reason='서버용',evidence=evidence)])])


def test_one_tool_at_a_time() -> None:
    local=Local()
    def decide(data: dict) -> h.Decision:
        if 'segment_descriptions' not in data:
            assert 'sales_orders' not in data
            return h.Decision(action='get_segment_details',segments=[])
        assert data['available_tools']==['get_sales_info']
        return finish('1','AI서버 부품')
    records,tools=asyncio.run(h.classify(local,firm('1'),decide))
    assert tools==[*h.REQUIRED,'get_segment_details']
    assert records[0]['source']=='get_segment_details'


def test_unseen_evidence_and_duplicate_calls() -> None:
    local=Local()
    with pytest.raises(ValueError):
        asyncio.run(h.classify(local,firm('1'),lambda _:finish('1','AI서버 부품')))
    assert len(local.calls)==2
    with pytest.raises(ValueError):
        asyncio.run(h.classify(local,firm('1'),lambda _:h.Decision(action='get_sales_info',segments=[])))
    assert len(local.calls)==5


def test_resume_after_failure() -> None:
    local=Local()
    firms=[firm('1'),firm('2')]
    def decide(data: dict) -> h.Decision:
        return h.Decision(action='finish',segments=[dict(cell_id=data['company'],matches=[])])
    def stop(data: dict) -> h.Decision:
        if data['company']=='2':
            raise RuntimeError('interrupted')
        return decide(data)
    with closing(sqlite3.connect(':memory:')) as db:
        with pytest.raises(RuntimeError):
            asyncio.run(h.process(local,firms,db,stop,'mock'))
        assert db.execute('SELECT receipt FROM runs').fetchall()==[('1',)]
        local.calls.clear()
        asyncio.run(h.process(local,firms,db,decide,'mock'))
        assert local.calls==[('2',name) for name in h.REQUIRED]
        assert db.execute('SELECT count(*) FROM matches').fetchone()[0]==2

