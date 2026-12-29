"""Public API contracts. No raw model prompts or internal review traces."""
from datetime import date
from pydantic import BaseModel, Field


class Segment(BaseModel):
    item: str
    ratio: float = Field(ge=0, le=1)
    amount: float | None
    theme: str | None
    relation: str
    status: str
    reason: str | None
    cell: str | None
    kind: str


class Company(BaseModel):
    code: str
    name: str
    receipt: str
    currency: str
    total: float | None
    segments: list[Segment]


class Evidence(BaseModel):
    code: str
    receipt: str
    quotes: list[str]


class Holding(BaseModel):
    code: str
    name: str
    weight: float | None


class Group(BaseModel):
    group: str
    members: list[str]
    stock_pct: float
    direct: float
    partial: float
    unconfirmed: float
    other_theme: float
    tag_companies: int
    thin: bool
    na: bool


class Fund(BaseModel):
    code: str
    name: str
    issuer: str | None
    listed: str | None
    index: str | None
    target: str | None
    groups: list[Group]
    holdings: list[Holding]
    rules: dict


class Explorer(BaseModel):
    day: date
    period: str | None
    model: str
    version: str
    funds: list[Fund]
    companies: dict[str,Company]
    aliases: dict[str,str]


class History(BaseModel):
    dates: list[date]
    etfs: dict[str,dict]


class Basket(BaseModel):
    date: date
    d1: date | None
    d3: date | None
    fin_period: str | None
    themes: list[str]
    co: dict[str,dict]


class Overview(BaseModel):
    day: date
    period: str | None
    funds: list[dict]


class Detail(BaseModel):
    day: date
    period: str | None
    holdings: list[dict]