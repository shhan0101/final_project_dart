"""KRX와 DB에 접속하지 않고 가짜 자료로 수집 규칙을 확인한다."""
import os
import sys
import unittest
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import krx_etf  # noqa: E402
from krx_etf import CAPS, COLS, Stop, bad_sums, classify_etfs, collect, domestic_etfs, market_caps, markets  # noqa: E402
from theme_words import classify  # noqa: E402
from save_db import save, save_caps  # noqa: E402

DAY = "20261229"


def etf(code, name, listed="2025/01/02", asset="주식"):
    return dict(zip(COLS, [f"KR7{code}000", name, listed, "지수", "일반", "실물(패시브)", "국내", asset, "운용사"]))


def deposit(rows):
    return pd.DataFrame([r[1:] for r in rows], index=[r[0] for r in rows], columns=["구성종목명", "비중"])


class FakeStock:
    def __init__(self, files=None, kospi=("005930", "005935")):
        self.files, self.kospi = files or {}, kospi

    def get_market_ticker_list(self, date, market):
        return self.kospi if market == "KOSPI" else ("277810",)

    def get_etf_portfolio_deposit_file(self, code, date):
        return self.files.get(code, deposit([]))

    def get_market_cap(self, date, market):
        return pd.DataFrame([[1, 2, 3, 4, 5]], index=["005930" if market == "KOSPI" else "277810"], columns=CAPS)


class FakeCursor:
    def __init__(self):
        self.sql, self.rows = [], {}

    def execute(self, sql, args=None):
        self.sql.append(sql)

    def executemany(self, sql, rows):
        self.rows[sql.split()[2]] = rows


class CollectTest(unittest.TestCase):
    def setUp(self):
        krx_etf.empty_run = 0
        p = patch("krx_etf.time.sleep")
        p.start()
        self.addCleanup(p.stop)

    def test_names(self):
        for name, label, themes in [
            ("SOL 한국AI소프트웨어", "테마", ["AI", "IT/소프트웨어"]),
            ("DAISHIN 코스피", "시장대표", []),
            ("KODEX 필수소비재", "테마", ["소비재/유통"]),
            ("HANARO Fn5G산업", "테마", ["통신"]),
            ("TIGER 현대차그룹플러스", "그룹주", []),
            ("KODEX 가나다", "미분류", []),
        ]:
            self.assertEqual(classify(name)[:2], (label, themes), name)

    def test_etf_list(self):
        table = pd.DataFrame([etf("000002", "B 혁신"), etf("000005", "E 코스피"), etf("000001", "A 로봇"), etf("000003", "C 로봇채권", asset="채권"),
                              etf("000004", "D 로봇", listed="2026/12/30")])
        basic = lambda: type("Basic", (), {"fetch": lambda self: table})()  # noqa: E731
        cls, theme = classify_etfs(domestic_etfs(basic, DAY))
        self.assertEqual([r[2] for r in cls], ["테마", "복합 테마", "시장대표"])
        self.assertEqual([r[0] for r in theme], ["000001"])

    def test_holiday(self):
        with self.assertRaises(Stop) as e:
            markets(FakeStock(kospi=()), DAY)
        self.assertEqual(e.exception.kind, "휴장일")

    def test_split(self):
        stock = FakeStock({"000001": deposit([("005935", "삼성전자우", 60.0), ("277810", "레인보우로보틱스", 39.5), ("KRW", "원화예금", 0.5)])})
        info = ["000001", "A 로봇", "로봇", "", "", "", ""]
        lst, hold, empty = collect(stock, [info], DAY, markets(stock, DAY))
        self.assertEqual([(r[2], r[3], r[6]) for r in hold], [("005935", "005930", 60.0), ("277810", "277810", 39.5)])
        self.assertEqual((lst[0][7:], empty, bad_sums(lst)), ([2, 99.5, 0.5], [], []))
        lst[0][8] = 90.0
        self.assertEqual(len(bad_sums(lst)), 1)

    def test_two_empty_results_stop(self):
        theme = [[c, c, "로봇", "", "", "", ""] for c in ("000001", "000002")]
        self.assertEqual(collect(FakeStock(), theme[:1], DAY, {})[2], ["000001 000001"])
        with self.assertRaisesRegex(Stop, "연속 2번"):
            collect(FakeStock(), theme[1:], DAY, {})

    def test_save(self):
        cur = FakeCursor()
        save(cur, "2026-12-29", {"etf_classification": [["000001", "A", "테마", "", "", "", "", ""]], "theme_etf": [], "etf_holding": []})
        self.assertIsNone(cur.rows["public.etf_classification"][0][3])  # 빈 칸은 NULL
        self.assertIn("delete from public.etf_holding where base_date = %s", cur.sql)  # 다른 날짜는 지우지 않음
        save_caps(cur, "2026-12-29", market_caps(FakeStock(), DAY))
        self.assertEqual([r[1] for r in cur.rows["public.stock_daily"]], ["005930", "277810"])


if __name__ == "__main__":
    unittest.main()
