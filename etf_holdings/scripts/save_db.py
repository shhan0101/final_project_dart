"""수집 결과를 팀 DB(Supabase) 표에 저장한다. 표가 없으면 만들고, 커밋은 부르는 쪽이 한다.

- 날짜별 표(etf_holding, theme_etf, stock_daily)는 그 기준일 줄만, etf_classification은 전부 지우고 다시 넣는다
- 표마다 RLS를 켜서 밖에서 읽지 못하게 한다
"""
from krx_etf import CAPS, HEADS

TABLES = {  # 표 이름: (기준 칸, 숫자 칸)
    "etf_classification": (["etf_code"], []),
    "theme_etf": (["base_date", "etf_code"], ["주식종목수", "주식비중합%", "주식외비중%"]),
    "etf_holding": (["base_date", "etf_code", "ticker"], ["weight%"]),
}


def q(name):
    return '"' + name + '"'


def replace(cur, table, key, types, rows, base_date):
    """types: 칸 이름 → 자료형. 표 만들기(없을 때) → 지우기 → 넣기"""
    cols = ", ".join(f"{q(c)} {t}" for c, t in types.items())
    cur.execute(f"create table if not exists public.{table} ({cols}, primary key ({', '.join(map(q, key))}))")
    cur.execute(f"alter table public.{table} enable row level security")
    if "base_date" in key:
        cur.execute(f"delete from public.{table} where base_date = %s", (base_date,))
    else:
        cur.execute(f"delete from public.{table}")
    # 칸 이름을 적어 넣음: 표에 다른 칸이 더 있어도 됨. 칸 이름의 %는 %%로(값 자리 %s와 헷갈리지 않게)
    names = ", ".join(q(c).replace("%", "%%") for c in types)
    cur.executemany(f"insert into public.{table} ({names}) values ({','.join(['%s'] * len(types))})", rows)


def save(cur, base_date, data):
    """data: 표 이름 → 줄들(칸 순서는 HEADS)"""
    for table, (key, nums) in TABLES.items():
        head, rows = HEADS[table], data[table]
        if "base_date" in key:
            head, rows = ["base_date"] + head, [[base_date] + r for r in rows]
        types = {c: "date" if c == "base_date" else "numeric" if c in nums else "text" for c in head}
        replace(cur, table, key, types, [[None if v == "" else v for v in r] for r in rows], base_date)


def save_caps(cur, base_date, rows):
    """rows: market_caps 결과"""
    types = {"base_date": "date", "ticker": "text", **{c: "bigint" for c in CAPS}}
    replace(cur, "stock_daily", ["base_date", "ticker"], types, [(base_date, *r) for r in rows], base_date)
