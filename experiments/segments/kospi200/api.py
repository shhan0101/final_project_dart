"""Local FastAPI entry point. Live classification always requires an explicit POST."""
import argparse
import asyncio
from contextlib import closing
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Path
from pydantic import BaseModel, ConfigDict

import hybrid as h

app = FastAPI(title='DART 사업부 테마 분류', version='1.0')
Code = Annotated[str, Path(pattern=r'^[0-9A-Z]{6}$')]
lock=asyncio.Lock()


class LiveRequest(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    live: Literal[True]


def company(code: str) -> dict:
    try:
        return h.cohort(h.DEFAULT_DB,code)[0]
    except ValueError as exc:
        raise HTTPException(404,'검산 완료된 공시가 없습니다.') from exc


@app.get('/companies')
def companies() -> list[dict]:
    """분류할 수 있는 기업과 검산 완료 사업부 목록."""
    return [dict(code=f['code'],company=f['company'],receipt=f['receipt'],segments=f['segments'])
            for f in h.cohort(h.DEFAULT_DB,None)]


async def execute(code: str,live: bool,audit: bool=False) -> list[dict]:
    company(code)
    try:
        return await h.run(argparse.Namespace(db=h.DEFAULT_DB,code=code,limit=1,
                                              live=live,audit=audit))
    except Exception as exc:
        raise HTTPException(502,'분류 실행 실패. MCP 연결, 입력 자료와 모델 설정을 확인하세요.') from exc


@app.get('/companies/{code}/check')
async def check(code: Code,audit: bool=False) -> dict:
    """무료 MCP 연결 검사. audit=true면 선택 도구까지 확인합니다."""
    return (await execute(code,False,audit))[0]


@app.post('/companies/{code}/classify')
async def classify(code: Code, request: LiveRequest) -> list[dict]:
    """유료 모델로 한 기업을 분류합니다. 동일 조건의 완료 결과가 있으면 재사용합니다."""
    if lock.locked():
        raise HTTPException(409,'다른 기업을 분류 중입니다.')
    async with lock:
        return await execute(code,request.live)


@app.get('/companies/{code}/themes')
def themes(code: Code) -> list[dict]:
    """저장된 결과와 실제 사용한 도구를 조회합니다. 모델을 호출하지 않습니다."""
    path=h.DEST/'themes.sqlite'
    f=company(code)
    if not path.exists():
        return []
    with closing(h.connect(path)) as db:
        return [dict(row) for row in db.execute(
            'SELECT * FROM runs JOIN matches USING(receipt) WHERE receipt=?',(f['receipt'],))]

