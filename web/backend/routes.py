from fastapi import APIRouter, HTTPException, Request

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


@router.get("/etfs")
def etfs(request: Request) -> Overview:
    return Overview(**request.app.state.service.index)


@router.get("/etfs/{code}")
def detail(request: Request, code: str) -> Detail:
    service = request.app.state.service
    if code not in service.details:
        raise HTTPException(404, "ETF가 없습니다")
    return Detail(day=service.day, period=service.period, holdings=service.details[code])
