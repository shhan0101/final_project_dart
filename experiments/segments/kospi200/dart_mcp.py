"""Local, read-only DART tools over stdio. No API credentials required."""
import argparse
import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from classify_only import ROOT, c, descriptions, sections_of, tables_of

DEFAULT_DB = ROOT / 'stopped' / 'segments.sqlite'
server = FastMCP('DART 2026Q3', log_level='WARNING')
readonly = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
database = DEFAULT_DB


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    return db


@lru_cache(maxsize=1)
def sections(path: Path, receipt: str) -> dict[str,str]:
    if not re.fullmatch(r'\d{14}',receipt):
        raise ValueError('접수번호 오류')
    with closing(connect(path)) as db:
        row = db.execute("SELECT receipt,sha256 FROM filings WHERE receipt=? AND period='2026Q3'",(receipt,)).fetchone()
    if not row:
        raise ValueError('해당 DB에 없는 접수번호')
    return sections_of(dict(row))


@server.tool(annotations=readonly)
def get_products(receipt: str) -> dict[str,list[str]]:
    """주요 제품 및 서비스 표와 용도를 조회한다."""
    return {'tables':tables_of(sections(database, receipt).get('2.주요제품및서비스',''))}


@server.tool(annotations=readonly)
def get_business_overview(receipt: str) -> dict[str,str]:
    """사업의 개요를 조회한다."""
    return {'overview':c.clean(sections(database, receipt).get('1.사업의개요',''))}


@server.tool(annotations=readonly)
def get_segment_details(receipt: str) -> dict[str,list[str]]:
    """제품의 사용처와 공급망 판단에 필요한 사업부별 설명을 조회한다."""
    return {'segment_descriptions':descriptions(sections(database, receipt).get('7.기타참고사항',''))}


@server.tool(annotations=readonly)
def get_sales_info(receipt: str) -> dict[str,list[str]]:
    """매출 및 수주상황에서 판매 품목과 공급 근거를 조회한다."""
    raw=sections(database,receipt).get('4.매출및수주상황','')
    return {'sales_orders':tables_of(raw)+descriptions(raw)}


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--db',type=Path,default=DEFAULT_DB)
    database=cli.parse_args().db.resolve()
    server.run(transport='stdio')

