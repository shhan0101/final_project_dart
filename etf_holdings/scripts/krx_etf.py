"""KRX에서 ETF 목록·구성종목을 받아, 국내 주식 ETF를 고르고 테마로 분류하고 구성종목을 주식과 나머지로 나눈다.

- KRX 요청은 모두 krx()를 거친다: 요청 사이 1.5초, 빈 결과가 연속 2번이면 Stop
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
from theme_words import OTHERS, classify  # noqa: E402

WEIGHT_MIN, WEIGHT_MAX = 99.5, 100.5  # ETF마다 주식+나머지 비중 합의 정상 범위
ORDER = ["테마", *OTHERS, "미분류"]
COLS = ["ISU_CD", "ISU_ABBRV", "LIST_DD", "ETF_OBJ_IDX_NM", "IDX_CALC_INST_NM2", "ETF_REPLICA_METHD_TP_CD",
        "IDX_MKT_CLSS_NM", "IDX_ASST_CLSS_NM", "COM_ABBRV"]  # 기본정보에서 쓰는 칸
TEST = "498410"  # 사전 점검에서 먼저 받아 보는 ETF(상장폐지되면 바꿈)
HEADS = {  # 표 이름 → 칸 이름. 웹과 순도 계산이 읽는 형식이라 이름·순서를 바꾸지 않음
    "etf_classification": ["etf_code", "etf_name", "분류", "theme_groups", "매칭단어", "운용방식", "운용사", "상장일"],
    "theme_etf": ["etf_code", "etf_name", "theme_groups", "상장일", "운용사", "기초지수", "복제방법", "주식종목수", "주식비중합%", "주식외비중%"],
    "etf_holding": ["etf_code", "etf_name", "ticker", "company_code", "stock_name", "market", "weight%"],
}
CAPS = ["종가", "시가총액", "거래량", "거래대금", "상장주식수"]  # stock_daily의 값 칸(KRX 칸 이름 그대로)

empty_run = 0


class Stop(Exception):
    """멈춤: 단계, 원인, 종류(실패/휴장일)"""
    def __init__(self, stage, reason, kind="실패"):
        super().__init__(reason)
        self.stage, self.reason, self.kind = stage, reason, kind


def connect():
    """pykrx를 불러옴. (stock, 기본정보 클래스)를 돌려줌"""
    for k in ("KRX_ID", "KRX_PW"):  # 값이 있으면 pykrx가 요청마다 로그인을 시도함. 로그인 없이 조회됨
        os.environ.pop(k, None)
    from pykrx import stock
    from pykrx.website.krx.etx.core import ETF_전종목기본종목
    return stock, ETF_전종목기본종목


def krx(label, fn, stage="① 받기"):
    """요청 1번. 빈 결과가 연속 2번이면 멈춤"""
    global empty_run
    r = fn()
    empty_run = empty_run + 1 if len(r) == 0 else 0
    if empty_run >= 2:
        raise Stop(stage, f"빈 결과 연속 2번({label}): 차단 의심")
    time.sleep(1.5)
    return r


def tickers(stock, date, m):
    """상장 종목 목록. 자료가 없는 날 pykrx가 칸 없는 표로 KeyError를 내면 빈 목록으로 봄"""
    try:
        return stock.get_market_ticker_list(date, market=m)
    except KeyError:
        return []


def markets(stock, date):
    """코스피·코스닥 종목 코드 묶음(요청 2번). 코스피가 비면 휴장일로 멈춤"""
    mk = {}
    for m in ("KOSPI", "KOSDAQ"):
        mk[m] = set(krx(f"종목목록 {m}", lambda m=m: tickers(stock, date, m), "⓪ 사전 점검"))
        if not mk[m]:
            raise Stop("⓪ 사전 점검", f"{m} 상장 종목 목록이 비어 있음", "휴장일" if m == "KOSPI" else "실패")
    return mk


def domestic_etfs(basic, date):
    """기본정보(요청 1번)에서 국내·주식·일반 ETF만. 기본정보는 늘 오늘 목록이라 기준일 뒤 상장한 ETF는 뺌"""
    b = krx("기본정보", lambda: basic().fetch(), "⓪ 사전 점검")
    if [c for c in COLS if c not in b.columns]:
        raise Stop("⓪ 사전 점검", f"기본정보에 없는 칸: {[c for c in COLS if c not in b.columns]}(KRX 형식 변경 의심)")
    etfs = b[(b.IDX_MKT_CLSS_NM == "국내") & (b.IDX_ASST_CLSS_NM == "주식") & (b.IDX_CALC_INST_NM2 == "일반")]
    etfs = etfs[etfs.LIST_DD.str.replace("/", "").str.replace("-", "") <= date]
    if len(etfs) == 0:
        raise Stop("⓪ 사전 점검", "국내·주식·일반 ETF가 0개(KRX 값 변경 의심)")
    return etfs


def precheck(stock, basic, date):
    """⓪ 사전 점검(요청 4번): 종목 목록, 기본정보, ETF 1개(TEST) 시험. (종목 묶음, ETF 표, 시험 구성종목)"""
    mk = markets(stock, date)
    etfs = domestic_etfs(basic, date)
    test = krx(f"구성종목 시험 {TEST}", lambda: stock.get_etf_portfolio_deposit_file(TEST, date), "⓪ 사전 점검")
    if len(test) == 0 or "비중" not in test.columns or "구성종목명" not in test.columns:
        raise Stop("⓪ 사전 점검", f"구성종목 시험({TEST}) 실패: 빈 결과이거나 칸이 다름 {list(test.columns)}")
    if not WEIGHT_MIN <= weight_sum(test) <= WEIGHT_MAX:
        raise Stop("⓪ 사전 점검", f"구성종목 시험({TEST}) 비중 합 {weight_sum(test):.2f}")
    return mk, etfs, test


def portfolio(stock, code, date):
    """ETF 하나의 구성종목 원본(요청 1번)"""
    return krx(f"구성종목 {code}", lambda: stock.get_etf_portfolio_deposit_file(code, date))


def weight_sum(df):
    return sum(float(w or 0) for w in df["비중"])


def classify_etfs(etfs):
    """ETF마다 분류 줄과, 테마 ETF 목록(theme_etf 줄의 앞 7칸: 코드, 이름, 테마, 상장일, 운용사, 기초지수, 복제방법)"""
    cls, theme = [], []
    for _, x in etfs.iterrows():
        code, name, listed = x.ISU_CD[3:9], x.ISU_ABBRV, x.LIST_DD.replace("/", "-")
        cat, g, words = classify(name)
        mode = "액티브" if "액티브" in x.ETF_REPLICA_METHD_TP_CD else "패시브"
        cls.append([code, name, cat, "|".join(g), "|".join(words), mode, x.COM_ABBRV, listed])
        if g:
            theme.append([code, name, "|".join(g), listed, x.COM_ABBRV, x.ETF_OBJ_IDX_NM, x.ETF_REPLICA_METHD_TP_CD])
    cls.sort(key=lambda r: (ORDER.index(r[2]), r[1]))
    return cls, theme


def split(code, name, df, mk):
    """구성종목 원본을 주식 줄과 나머지로 나눔. (주식 줄들, 주식 종목 수, 주식 비중 합, 나머지 비중 합)"""
    hold, st, oth, n = [], 0.0, 0.0, 0
    for t, d in df.iterrows():
        w = round(float(d["비중"] or 0), 2)  # KRX 비중은 소수 둘째 자리(pykrx가 19.1200008처럼 줌)
        m = next((m for m, s in mk.items() if t in s), "기타")
        if m == "기타":
            oth += w
            continue
        st += w
        n += 1
        hold.append([code, name, t, t[:5] + "0", d["구성종목명"], m, w])  # company_code: 우선주는 본주 코드로
    return hold, n, round(st, 2), round(oth, 2)


def collect(stock, theme, date, mk, test=None):
    """테마 ETF마다 구성종목을 받아 나눔(TEST는 사전 점검에서 받은 것을 씀). (theme_etf 줄들, 구성종목 줄들, 빈 결과)"""
    lst, hold, empty = [], [], []
    for info in theme:
        code, name = info[0], info[1]
        df = test if code == TEST and test is not None else portfolio(stock, code, date)
        if len(df) == 0:
            empty.append(f"{code} {name}")
            continue
        rows, n, st, oth = split(code, name, df, mk)
        hold += rows
        lst.append(info + [n, st, oth])
    return lst, hold, empty


def market_caps(stock, date):
    """코스피·코스닥 전 종목 시세(요청 2번, 코넥스 제외). [(종목코드, 종가, 시가총액, 거래량, 거래대금, 상장주식수)]"""
    rows = []
    for m in ("KOSPI", "KOSDAQ"):
        df = krx(f"시세 {m}", lambda m=m: stock.get_market_cap(date, market=m), "⑤ 시세")
        if len(df) == 0 or [c for c in CAPS if c not in df.columns]:
            raise Stop("⑤ 시세", f"시세 {m}이 비었거나 칸이 다름 {list(df.columns)}")
        rows += [(t, *map(int, r)) for t, r in zip(df.index, df[CAPS].values)]
    return rows


def bad_sums(lst):
    """theme_etf 줄 중 주식+나머지 비중 합이 WEIGHT_MIN~WEIGHT_MAX 밖인 것"""
    return [f"{r[0]} {r[1]}({r[8] + r[9]:.2f})" for r in lst if not WEIGHT_MIN <= r[8] + r[9] <= WEIGHT_MAX]
