import unittest
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import match_themes as matcher
from match_themes import secondary, result


class SecondaryTest(unittest.TestCase):
    sentences = [("매출", "매출 근거")]

    def test_per_segment_csv(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "sample.csv"
            source.write_text("company_code,company_name,period,segment_id,segment_name\n"
                              + "".join(f"000001,예시,2026,S{i},이름\n" for i in range(1, 5)), encoding="utf8")
            report = dict(rcept_no="20260101000001", parts={"사업": "장비 매출\n서비스 매출"})
            (root / "000001_2026.json").write_text(json.dumps(report), encoding="utf8")
            segments = {("000001", "2026"): [("S1", "장비", 0.6, "20260101000001"), ("S2", "서비스", 0.3, "20260101000001"),
                                            ("S3", "장비 > 미분류 잔여", 0.095, "20260101000001"), ("S4", "임대", 0.005, "20260101000001")]}
            reply = dict(segments=[
                dict(segment_id="S2", theme="은행", evidence=2, reason="서비스", sub_themes=[]),
                dict(segment_id="S1", theme="반도체", evidence=1, reason="장비",
                     sub_themes=[dict(theme=t, reason="용도", evidence=1) for t in ("AI", "자동차")]),
            ])
            with patch.multiple(matcher, PARTS_DIR=root, OUT_DIR=root / "out"), \
                    patch.object(matcher, "company_segments", return_value=segments), \
                    patch.object(matcher, "call_json", return_value=reply):
                matcher.run(source, "test", 4, False)
            with next((root / "out").glob("*.csv")).open(encoding="utf-8-sig") as file:
                mapped = {r["segment_id"]: (r["theme_name"], r["relation"], r["sub_theme_1"], r["sub_theme_2"])
                          for r in csv.DictReader(file)}
            self.assertEqual(mapped, {"S1": ("반도체", "direct", "AI", "자동차"), "S2": ("은행", "direct", "", ""),
                                      "S3": ("기타", "unknown", "", ""), "S4": ("기타", "direct", "", "")})

    def test_limit_and_duplicates(self):
        candidates = [dict(theme=t, evidence=1, reason="근거") for t in
                      ("반도체", "기타", "미등록", "AI", "AI", "자동차", "전력")]
        ans = dict(theme="반도체", evidence=1, sub_themes=candidates)
        subs = secondary(ans, self.sentences)
        self.assertEqual([s["theme"] for s in subs], ["AI", "자동차"])
        t = dict(company_name="테스트", segment_id="1", segment_name="사업")
        r = result(t, "반도체", "direct", "", "", "통과", "v", "1", subs)
        self.assertEqual((r["theme_name"], r["sub_theme_1"], r["sub_theme_2"]), ("반도체", "AI", "자동차"))
        self.assertIn("매출 근거", r["sub_evidence"])

    def test_no_evidence(self):
        sub = dict(theme="AI", evidence=2, reason="검토")
        ans = dict(theme="반도체", evidence=1, sub_themes=[sub])
        self.assertEqual(secondary(ans, self.sentences), [])
        sub["evidence"] = 1
        self.assertEqual(secondary(dict(ans, theme="기타"), self.sentences), [])
        self.assertEqual(secondary(dict(ans, evidence=0), self.sentences), [])

    def test_system_prompt(self):
        for t in matcher.THEMES.values():
            self.assertIn(t["definition"], matcher.SYSTEM)
            self.assertIn(t["boundary"], matcher.SYSTEM)
