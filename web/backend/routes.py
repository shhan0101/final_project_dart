from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from . import news as naver
from .schemas import Basket, Detail, Evidence, Explorer, History, Overview

router = APIRouter(prefix="/api")


@router.get("/explorer")
def explorer(request: Request) -> Explorer:
    return request.app.state.service.explorer


@router.get("/history")
def history(request: Request) -> History:
    return request.app.state.service.history


@router.get("/basket")
def basket(request: Request) -> Basket:
    return request.app.state.service.basket


@router.get("/companies/{code}/evidence")
def evidence(request: Request, code: str) -> Evidence:
    result = request.app.state.service.evidence.get(code)
    if result is None:
        raise HTTPException(404, "종목 근거가 없습니다")
    return result


@router.get("/news")
def news(q: str = "", sort: str = "sim", name: str = ""):
    def reply(status, body):
        return JSONResponse(body, status, headers={"Cache-Control": "no-store"})

    q, name = q.strip(), name.strip()
    if not q or len(q) > 60 or len(name) > 60:
        return reply(400, {"error": "검색어가 없거나 너무 깁니다."})
    client_id, client_secret = naver.naver_keys()
    if not (client_id and client_secret):
        return reply(503, {"error": "네이버 키가 없습니다(.env의 NAVER_CLIENT_ID / NAVER_CLIENT_SECRET)."})
    try:
        items = naver.search_naver(q, client_id, client_secret,
                                   sort="date" if sort == "date" else "sim", title_has=name)
    except Exception:
        return reply(502, {"error": "네이버에서 기사를 받지 못했습니다(키·호출 한도를 확인하세요)."})
    return reply(200, {"q": naver.sent_query(q, name), "from": "naver", "items": items})


@router.get("/etfs")
def etfs(request: Request) -> Overview:
    return Overview(**request.app.state.service.index)


@router.get("/etfs/{code}")
def detail(request: Request, code: str) -> Detail:
    service = request.app.state.service
    if code not in service.details:
        raise HTTPException(404, "ETF가 없습니다")
    return Detail(day=service.day, period=service.period, holdings=service.details[code])
