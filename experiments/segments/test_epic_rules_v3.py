"""Regression tests against the frozen local 2026Q3 experiment."""
from decimal import Decimal
from copy import deepcopy

import pytest
import epic_rules_v3 as rules


@pytest.fixture(scope='module')
def result(tmp_path_factory):
    out=rules.OUT
    try:
        rules.OUT=tmp_path_factory.mktemp('gross')
        yield rules.run()
    finally:
        rules.OUT=out


def test_coverage(result):
    summary,details=result
    assert len({a['종목코드'] for a in summary})==len(summary)==200
    assert sum(a['금액비교'] for a in summary)>=310
    for a in summary:
        rows=[r for r in details if r['종목코드']==a['종목코드']]
        assert len(rows)==a['공시행']
        if not rows or a['기준']=='REVIEW':
            continue
        assert sum(r['규칙원'] for r in rows)==a['분모원']
        assert abs(sum(r['비중'] for r in rows)-1)<Decimal('1e-20')


def test_hierarchy(result):
    rows=result[1]
    cement=[r for r in rows if r['기업']=='아세아']
    assert len(cement)==3
    assert next(r['규칙원'] for r in cement if r['공시명']=='시멘트부문')==761736000000
    assert next(r['규칙원'] for r in rows if r['기업']=='BGF리테일' and r['공시명']=='기타부문')==114332000000


def test_reconciliation(result):
    for name in ['SK','대한항공','한국가스공사','POSCO홀딩스','효성중공업','세아베스틸지주','OCI','녹십자','LG화학']:
        a=next(r for r in result[0] if r['기업']==name)
        assert a['기준']=='GROSS'
        assert abs(a['분모원']+a['후보조정원']-a['연결원'])<=500000
    rows=[r for r in result[1] if r['기업']=='LG화학']
    assert sum(r['총매출원']-r['내부매출원']-r['외부매출원'] for r in rows)==1445120000000


def test_mirror_rejects_wrong_subtotal():
    d=rules.trial.data['003490']
    t=deepcopy(next(t for t in d['t'] if t['k']==139))
    assert list(rules.mirrored(t,d['main']))
    t['r'][0][1][4][2]+=1000000
    assert not list(rules.mirrored(t,d['main']))

