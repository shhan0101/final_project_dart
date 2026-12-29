from datetime import date
import unittest

from .service import classify_items, series_for


def item(code, theme, ratio):
    return dict(code=code, label=theme, ratio=ratio, receipt="1", relation="direct",
                verdict="통과", status="matched", item="부문", revenue=None, kind="parent",
                reason=None, evidence="공시", cell=None, name="예시", total=None, currency="KRW")


class ServiceTest(unittest.TestCase):
    def test_finance_group_preserves_source(self):
        companies, shares, evidence, _ = classify_items([
            item("a", "은행", .6), item("a", "보험", .4), item("b", "게임", 1)])
        self.assertEqual(shares["a"]["금융"][0], 1)
        self.assertEqual(companies["a"].segments[1].theme, "보험")
        self.assertEqual(shares["b"]["게임"][0], 1)
        self.assertEqual(evidence["a"].quotes, ["공시", "공시"])

    def test_missing_ratio_or_mixed_receipts(self):
        rows = [item("a", "AI", .5), item("a", "게임", .5), item("b", "AI", None)]
        rows[0]["receipt"] = "2"
        self.assertEqual(classify_items(rows)[0], {})

    def test_history_normalizes_stock_and_keeps_unknown(self):
        shares = classify_items([item("a", "AI", .5), item("a", "기타", .5)])[1]
        points = [(date(2026, 1, i), [dict(code="a", name="A", weight=w),
                                     dict(code="b", name="B", weight=20)])
                  for i, w in enumerate([60, 80], 1)]
        history = series_for(points, "AI", shares)
        self.assertEqual(history["series"][0]["purity"], 37.5)
        self.assertEqual(history["series"][0]["unconfirmed"], 50)
        self.assertEqual(history["moves"][0]["delta_purity"], 2.5)
