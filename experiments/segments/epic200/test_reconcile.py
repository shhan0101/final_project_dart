from contextlib import closing
from decimal import Decimal
import sqlite3
import pytest

from build import OUT, ROOT, initial_section
from reconcile import amounts, links, quarters, read, verdict
from hierarchy import recover, revenue_context, nested, c
from review_agent import Decision, validate
from summarize import estimate


def test_structural_scope():
    assert initial_section(["한국","중국","기타 및 연결조정"])=="지역 구분"
    assert initial_section(["국내","해외","제품"])=="기본"
    assert initial_section(["A (총매출액)","A (순매출액)"])=="총액과 순액 혼재"
    assert initial_section(["전자","(지역별)","중국","미국"])=="기본"


def test_period_and_tolerance():
    assert quarters("2027Q1")==["2027-03"]
    assert quarters("2026Q4")==["2026-03","2026-06","2026-09","2026-12"]
    with pytest.raises(ValueError):
        quarters("2026Q5")
    assert verdict(1001,1000)=="NEAR"
    assert verdict(1002,1000)=="DIFFERENT"
    assert verdict(1,0)=="DIFFERENT"
    assert verdict(None,0)=="UNPAIRED"
    ctx="CFY2027dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember"
    xml=f'AASSOCNOTE="D-0-3-2-0"<TE ACODE="ifrs-full_Revenue" ACONTEXT="{ctx}" ADECIMAL="-3">128</TE>AASSOCNOTE="D-0-3-3-0"'
    assert revenue_context(xml,"2027Q3",128000)==ctx
    assert not revenue_context(xml,"2026Q3",128000)
    assert not revenue_context(xml.replace("TQA","TQQ"),"2027Q3",128000)


def test_match_disallows_duplicate_and_unsafe():
    rows=[{"공시명":"항공부문"},{"공시명":"HDB"}]
    assert links(rows,["항공","항공사업","HDB (Home Care)"])=={1:(2,"acronym")}
    assert links([{"공시명":"기타","연결근거":"범위 검토"}],["기타"])=={}
    assert links([{"공시명":"AUTO"},{"공시명":"AUTO"}],["AUTO"])=={}


def test_amounts_never_mix_basis():
    rows=[dict(규칙원="9000",기준="GROSS",부문조정원="-1000",원문위치="T1:R1C1"),
          dict(규칙원="2000",기준="GROSS",부문조정원="0",원문위치="T1:R1C2")]
    assert amounts(rows,[],10000,False)[1]==[8000,2000]
    assert amounts(rows,[],10000,True)[1]==[9000,2000]
    rows[1]["부문조정원"]=""
    assert amounts(rows,[],10000,False)[1]==[9000,2000]


def test_agent_validation_and_cost():
    p=dict(dart={"D1":"일","D2":"이"},epic={"E1":"통합"},sources={"T1":"두 사업을 통합"})
    d=Decision(scope="GROUP",links=[dict(dart=["D1","D2"], epic=["E1"])],evidence="T1",
               quote="두 사업을 통합",products=[],reason="통합")
    numbers={"D1":2,"D2":3,"E1":5}
    assert validate(d,p,numbers)[0]["verdict"]=="EXACT"
    with pytest.raises(ValueError):
        validate(d.model_copy(update={"quote":"원문에 없는 문장"}),p,numbers)
    with pytest.raises(ValueError):
        validate(d.model_copy(update={"links":d.links*2}),p,numbers)
    assert estimate({"input_tokens":100,"input_tokens_details":{"cache_write_tokens":80,"cached_tokens":10},
                     "output_tokens":20})==Decimal("0.0000211")


def test_snapshot_and_no_regression():
    with closing(sqlite3.connect((OUT/"2026Q3/reconcile.sqlite").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("attach database ? as old",((OUT/"epic200.sqlite").as_uri()+"?mode=ro",))
        assert db.execute("select count(*),sum(all_close),sum(all_close and period_status='BALANCED') from review").fetchone()==(200,66,56)
        assert not db.execute("""select code from old.epic_2026q3_review where entries=close_rows and entries>0
             except select code from review where all_close""").fetchall()
        assert db.execute("select count(*) from comparison where verdict in ('EXACT','NEAR')").fetchone()==(334,)
        assert db.execute("select sum(dart_krw) from comparison where code='000120'").fetchone()==(9952666802000,)
        assert db.execute("select count(*) from comparison where code='004170' and dart_label='백화점'").fetchone()==(1,)
        assert db.execute("select count(*) from comparison where code='006260' and dart_label is not null").fetchone()==(8,)
        assert db.execute("select count(*) from review where basis like 'BUSINESS%'").fetchone()==(5,)


def test_subtotal_and_prior_context_rejected():
    from audit30 import xml
    s=xml({"receipt":"20261116001775"})
    _,main,tables,_=c.locate(s,"ifrs-full_Revenue")
    t=tables[80]
    assert len(nested(t,5283726402527,main[-1]))==6
    assert not nested(t,5283726402527,main[-1].replace("TQA","TQQ"))
    t.cells["R7C2"]="88,910"
    assert not nested(t,5283726402527,main[-1])


def test_business_candidates_reconcile():
    hashes={r["receipt"]:r["sha256"] for r in read(ROOT/"results/2026Q3/reports.csv")}
    for r in read(ROOT/"results/2026Q3/rule_v3/summary.csv"):
        if r["종목코드"] not in {"000100","003230","004020","005420","361610"}:
            continue
        digest=hashes[r["접수번호"]]
        assert recover(r,digest,"2026Q3")[0]["기준"].startswith("BUSINESS")
        assert not recover(r,"wrong","2026Q3")
        assert not recover(dict(r,연결원="1"),digest,"2026Q3")
