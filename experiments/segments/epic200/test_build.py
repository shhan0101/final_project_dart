from contextlib import closing
import sqlite3
from decimal import Decimal, ROUND_HALF_UP

import pytest
from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string

from build import OUT, ROOT, audit, won


@pytest.fixture(scope="module")
def db():
    with closing(sqlite3.connect((OUT/"epic200.sqlite").as_uri()+"?mode=ro",uri=True)) as conn:
        yield conn


def test_population(db):
    assert db.execute("select count(*),sum(both_checks) from epic_2026q3_review").fetchone()==(200,44)
    assert db.execute("select count(*) from epic_company").fetchone()==(200,)
    assert db.execute("pragma foreign_key_check").fetchall()==[]
    assert db.execute("select count(*) from epic_dart_check where dart_krw is not null").fetchone()==(607,)
    assert not db.execute("select 1 from epic_dart_check where quarters<3 and epic_ytd_krw is not null").fetchone()
    assert not db.execute("select 1 from epic_segments where status<>'BALANCED' and share_before_adjustments is not null").fetchone()
    assert not db.execute("""select code,sheet,period from epic_reconciled group by code,sheet,period
                           having abs(sum(share_before_adjustments)-1)>0.0000001""").fetchone()


def test_boundaries(db):
    def labels(code):
        return [r[0] for r in db.execute("select label from epic_segments where code=? and period='2026-09' order by row_no",(code,))]
    assert labels("005930")==["DX부문","DS부문","SDC (구 DP)","Harman"]
    assert labels("000080")==["소주","맥주","생수","기타"]
    assert labels("005380")==["자동차부문","금융부문","기타부문"]
    assert "염소계열" in labels("004000")
    assert labels("066570").count("VS")==1
    assert labels("035420")==["네이버 플랫폼","파이낸셜 플랫폼","글로벌 도전"]
    for c in ["000270","105560","241560","139480","000880","004370"]:
        assert labels(c)==[]
    assert db.execute("select gap_krw from epic_period where code='000080' and period='2026-09'").fetchone()==(4684,)
    assert db.execute("select status from epic_period where code='005930' and period='2026-09'").fetchone()==("GAP",)


def test_amounts():
    assert won(394287.401537)==394287401537
    assert won(0)==0
    with pytest.raises(ValueError):
        won(None)
    assert audit("매출액",100,[("a","segment",100),("a","segment",0)],True)[-1]=="AMBIGUOUS"
    assert audit("매출액",100,[("a","segment",100),("a","mixed",0)],True)[-1]=="MIXED"
    assert audit("매출액",None,[],False)[-1]=="NO_DATA"


def test_excel_round_trip(db):
    # Re-open every source and compare stored values against original typed cells.
    for code,path in db.execute("select code,source_file from epic_company"):
        with closing(load_workbook(ROOT/path, read_only=True, data_only=True)) as wb:
            for sheet in ("FS-A","FS-Q"):
                rows=list(wb[sheet].values)
                facts=list(db.execute("""select p.source_column,v.row_no,v.raw_value,v.amount_krw,p.period
                    from epic_value v join epic_period p using(code,sheet,period)
                    where v.code=? and v.sheet=?""",(code,sheet)))
                for col,row,raw,amount,period in facts:
                    j=column_index_from_string(col)-1
                    assert rows[6][j].strftime("%Y" if sheet=="FS-A" else "%Y-%m")==period
                    val=rows[row-1][j]
                    assert str(val)==raw
                    if amount is not None:
                        assert Decimal(str(val)).scaleb(6).quantize(Decimal(1),rounding=ROUND_HALF_UP)==amount
                indexes=[r[0] for r in db.execute("select row_no from epic_line where code=? and sheet=?",(code,sheet))]
                assert len(facts)==sum(v is not None for i in indexes for v in rows[i-1][3:])
