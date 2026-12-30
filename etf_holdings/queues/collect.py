"""테마 ETF 구성종목과 시세를 받아 팀 DB에 저장한다. 평일 17:00에 Vercel이 자동으로 실행한다.

- 1회차(start): 오늘 기록 줄을 먼저 만들고(이미 있으면 끝) → 사전 점검 → 분류 → 테마 ETF 앞쪽 절반 → 2회차로 메시지
- 2회차(finish): 결과가 빈칸일 때만, DB 자물쇠를 잡고 → 뒤쪽 절반 → 합치기 → 비중 합 검산 → 표 3개 저장 → 시세 → 성공 기록
- 시세(stock_daily)만 실패하면 구성종목은 그대로 저장하고 결과는 "성공", 이유 칸에 "시세 실패 ..."를 적음
- 멈추면 기록 줄에 결과(실패/휴장일)·단계·이유를 적고 끝. 다시 시도하지 않고 받은 것은 저장하지 않음
- 기록 줄의 결과가 빈칸으로 남아 있으면 도중에 끊긴 것
- 환경 변수: SUPABASE_DB_URL

실패한 날을 PC에서 다시 받기: python queues/collect.py <YYYY-MM-DD>
"""
import asyncio
import os
import sys
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import psycopg
from vercel.queue import send, subscribe

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # etf_holdings 폴더
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import krx_etf  # noqa: E402
from krx_etf import WEIGHT_MAX, WEIGHT_MIN, Stop, bad_sums, classify_etfs, collect, connect, market_caps, precheck  # noqa: E402
from save_db import save, save_caps  # noqa: E402

KST = ZoneInfo("Asia/Seoul")
LOG = """create table if not exists public.etf_collect_log (
    base_date date primary key,
    "결과" text check ("결과" in ('성공', '실패', '휴장일')),
    "단계" text, "이유" text, "테마ETF수" integer, "구성행수" integer,
    "시작" timestamp(0), "끝" timestamp(0));
alter table public.etf_collect_log enable row level security"""
NOW = "(now() at time zone 'Asia/Seoul')::timestamp(0)"


def db(autocommit=True):
    return psycopg.connect(os.environ["SUPABASE_DB_URL"], autocommit=autocommit)


def end(day, kind, stage, reason):
    """기록 줄에 멈춘 결과(실패/휴장일)·단계·이유를 적음"""
    with db() as conn:
        conn.execute(f'update public.etf_collect_log set "결과" = %s, "단계" = %s, "이유" = %s, "끝" = {NOW} where base_date = %s',
                     (kind, stage, reason, day))


def round1(day):
    """1회차. 2회차에 넘길 내용(dict)을 돌려줌. 이미 시작한 날이거나 멈췄으면 None"""
    with db() as conn:
        conn.execute(LOG)
        if conn.execute(f'insert into public.etf_collect_log (base_date, "시작") values (%s, {NOW}) on conflict do nothing',
                        (day,)).rowcount == 0:
            return None
    stage, ymd = "⓪ 사전 점검", day.replace("-", "")
    try:
        krx_etf.empty_run = 0  # 같은 서버를 다시 쓸 때 지난 실행의 빈 결과 수가 남지 않게
        stock, basic = connect()
        mk, etfs, test = precheck(stock, basic, ymd)
        cls, theme = classify_etfs(etfs)
        half = (len(theme) + 1) // 2
        stage = "① 받기"
        lst, hold, empty = collect(stock, theme[:half], ymd, mk, test)
        return {"day": day, "mk": {m: sorted(s) for m, s in mk.items()}, "cls": cls, "rest": theme[half:],
                "lst": lst, "hold": hold, "empty": empty}
    except Stop as e:
        end(day, e.kind, e.stage, e.reason)
    except Exception as e:  # 인터넷 끊김 등 예상 못 한 오류도 기록은 남김
        end(day, "실패", stage, f"{type(e).__name__}: {e}")
    return None


def round2(p):
    """2회차. 표 3개·시세 저장과 성공 기록을 한 트랜잭션으로 함"""
    day, stage = p["day"], "① 받기"
    with db(autocommit=False) as conn:
        try:
            if not conn.execute("select pg_try_advisory_xact_lock(hashtext('etf_collect_' || %s))", (day,)).fetchone()[0]:
                return  # 같은 날짜 2회차가 이미 돌고 있음
            row = conn.execute('select "결과" from public.etf_collect_log where base_date = %s', (day,)).fetchone()
            if row is None or row[0] is not None:
                return  # 기록 줄이 없거나 이미 끝난 날
            krx_etf.empty_run = 0
            stock, _ = connect()
            mk = {m: set(s) for m, s in p["mk"].items()}
            lst, hold, empty = collect(stock, p["rest"], day.replace("-", ""), mk)
            lst, hold = p["lst"] + lst, p["hold"] + hold
            stage = "③ 저장 전 검산"
            bad = bad_sums(lst)
            if bad:
                raise Stop(stage, f"비중 합 {WEIGHT_MIN}~{WEIGHT_MAX} 밖 ETF {len(bad)}개: {', '.join(bad[:5])}")
            stage = "④ 저장"
            with conn.cursor() as cur:
                save(cur, day, {"etf_classification": p["cls"], "theme_etf": lst, "etf_holding": hold})
            empty = p["empty"] + empty
            notes = [f"구성종목 빈 결과: {', '.join(empty)}"] if empty else []
            try:  # 시세은 저장점 안에서: 실패하면 시세만 되돌리고 구성종목은 저장
                caps = market_caps(stock, day.replace("-", ""))
                with conn.transaction(), conn.cursor() as cur:
                    save_caps(cur, day, caps)
            except Exception as e:
                notes.append(f"시세 실패 {type(e).__name__}: {e}")
            conn.execute(f'update public.etf_collect_log set "결과" = %s, "이유" = %s, "테마ETF수" = %s, "구성행수" = %s, '
                         f'"끝" = {NOW} where base_date = %s',
                         ("성공", " / ".join(notes) or None, len(lst), len(hold), day))
            conn.commit()
        except Exception as e:
            conn.rollback()  # 저장하던 것은 모두 되돌림
            kind, stage, reason = (e.kind, e.stage, e.reason) if isinstance(e, Stop) else ("실패", stage, f"{type(e).__name__}: {e}")
            end(day, kind, stage, reason)


def today(message):
    """예약 메시지의 scheduledAt(UTC, 지연 시간 빠짐)을 한국 날짜 YYYY-MM-DD로"""
    return datetime.fromisoformat(message["scheduledAt"]).astimezone(KST).strftime("%Y-%m-%d")


# 오래 걸리는 일은 스레드에서 돌려 메시지 임대 연장(SDK가 함)이 멈추지 않게 함. max_attempts=1: 실패해도 다시 보내지 않음
@subscribe(topic="etf-collect-start", max_attempts=1)
async def start(message: dict[str, Any]) -> None:
    day = today(message)
    p = await asyncio.to_thread(round1, day)
    if p:
        try:
            await send("etf-collect-second", p)
        except Exception as e:
            await asyncio.to_thread(end, day, "실패", "① 받기", f"2회차로 넘기기 실패 {type(e).__name__}: {e}")


@subscribe(topic="etf-collect-second", max_attempts=1)
async def finish(message: dict[str, Any]) -> None:
    await asyncio.to_thread(round2, message)


def retry(day):
    """PC에서 하루치를 다시 받음. 성공, 휴장일, 진행 중인 날은 건드리지 않음"""
    now = datetime.now(KST)
    if day > f"{now:%Y-%m-%d}" or (day == f"{now:%Y-%m-%d}" and now.hour < 17):
        sys.exit("오늘 자료는 17시 이후에 받음(장중 비중이 들어가지 않게)")
    with db() as conn:
        conn.execute(LOG)
        # 결과가 빈칸인 줄은 시작한 지 1시간이 지났을 때만 끊긴 것으로 봄
        conn.execute(f"""delete from public.etf_collect_log where base_date = %s
                         and ("결과" = '실패' or ("결과" is null and "시작" < {NOW} - interval '1 hour'))""", (day,))
    p = round1(day)
    if p:
        round2(p)
    with db() as conn:
        print(conn.execute('select "결과", "단계", "이유", "테마ETF수", "구성행수" from public.etf_collect_log where base_date = %s', (day,)).fetchone())


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT, ".env"))
    retry(datetime.strptime(sys.argv[1], "%Y-%m-%d").strftime("%Y-%m-%d"))
