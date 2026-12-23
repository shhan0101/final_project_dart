from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .repository import read_snapshot
from .purity import estimate, classify


def build(day, period, funds, holdings, sales):
    if not day or not funds:
        raise ValueError("No common ETF snapshot")
    stocks, items = defaultdict(list), defaultdict(list)
    for row in sales:
        row["theme"] = classify(row)
        items[row["code"]].append(row)
    for h in holdings:
        h["sales"] = items.get(h["code"], [])
        stocks[h.pop("fund")].append(h)
    details = {}
    for f in funds:
        rows = stocks[f["code"]]
        f.update(estimate(f["themes"], rows))
        if f["eligibility"] != "포함":
            f["purity"] = None
            for h in rows:
                h["contribution"] = None
        f["count"] = len(rows)
        f["covered"] = sum(bool(h["sales"]) for h in rows)
        f["top"] = sum(h["weight"] for h in rows[:10]) if rows and all(h["weight"] is not None for h in rows[:10]) else None
        f["leader"] = rows[0]["name"] if rows else None
        details[f["code"]] = rows
    return dict(day=day, period=period, funds=funds), details


@asynccontextmanager
async def lifespan(app):
    app.state.index, app.state.details = build(*read_snapshot())
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.get("/api/etfs")
def etfs():
    return app.state.index


@app.get("/api/etfs/{code}")
def detail(code: str):
    if code not in app.state.details:
        raise HTTPException(404)
    return dict(day=app.state.index["day"], holdings=app.state.details[code])


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parents[1] / "frontend" / "public", html=True))
