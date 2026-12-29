import unittest
from decimal import Decimal
from .purity import classify, estimate


class ThemeTest(unittest.TestCase):
    def test_theme_labels(self):
        for label, expected in [('기타금융업','기타금융'),('기타 매출',None),('디스플레이','IT/하드웨어'),
                                ('신발','소비재/유통'),('은행업','은행')]:
            self.assertEqual(classify(dict(item=label, parent='',status='')), expected)

    def test_main_only(self):
        sales = [dict(receipt="1", theme=t, ratio=Decimal(r)) for t, r in
                 [("AI", ".6"), ("반도체", ".3"), (None, ".1")]]
        sales[0]["sub_themes"] = ["반도체", "전력"]
        rows = [dict(weight=Decimal(80), sales=sales)]
        result = estimate("반도체", rows)
        self.assertEqual(result, {"purity": 24, "unclassified": 8})
        self.assertEqual(estimate("AI|반도체", rows)["purity"], 72)
