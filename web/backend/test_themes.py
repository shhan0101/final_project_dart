import unittest
from decimal import Decimal
from .purity import estimate


class ThemeTest(unittest.TestCase):
    def test_main_only(self):
        sales = [dict(receipt="1", theme=t, ratio=Decimal(r)) for t, r in
                 [("AI", ".6"), ("반도체", ".3"), (None, ".1")]]
        sales[0]["sub_themes"] = ["반도체", "전력"]
        rows = [dict(weight=Decimal(80), sales=sales)]
        result = estimate("반도체", rows)
        self.assertEqual(result, {"purity": 24, "unclassified": 8})
        self.assertEqual(estimate("AI|반도체", rows)["purity"], 72)
