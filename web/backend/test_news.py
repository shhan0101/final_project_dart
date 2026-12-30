import io
import json
import unittest
import urllib.parse
from unittest.mock import patch

from web.backend import news, routes


class NewsTest(unittest.TestCase):
    def test_search_strips_bold_and_skips_unsafe_links(self):
        body = {"items": [
            {"title": "<b>삼성</b> &amp; 반도체", "originallink": "https://www.example.com/a",
             "pubDate": "Tue, 29 Dec 2026 20:00:00 +0000", "description": "<b>발췌</b>"},
            {"title": "x", "link": "javascript:alert(1)"},
        ]}
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(body).encode())):
            items = news.search_naver("삼성", "id", "secret")
        self.assertEqual(items, [{"title": "삼성 & 반도체", "source": "example.com", "date": "2026-12-30",
                                  "link": "https://www.example.com/a", "desc": "발췌"}])

    def test_title_filter_reads_100_and_keeps_count(self):
        titles = ["시황 요약", "s-oil 배당 공시", "S-Oil 수소 투자", "S-OIL 공장 증설"]
        body = {"items": [{"title": x, "link": "https://example.com/a", "description": ""} for x in titles]}
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(body).encode())) as opened:
            items = news.search_naver("S-Oil", "id", "secret", count=2, title_has="S-Oil")
        self.assertEqual([x["title"] for x in items], ["s-oil 배당 공시", "S-Oil 수소 투자"])
        self.assertIn("display=100", opened.call_args.args[0].full_url)

    def test_name_must_be_its_own_word(self):
        self.assertTrue(news._names("삼성·SK 협력", "SK"))
        self.assertTrue(news._names("테스가 수주", "테스"))
        self.assertTrue(news._names("㈜한진, 로봇 배송", "한진"))
        self.assertFalse(news._names("SK하이닉스 수주", "SK"))
        self.assertFalse(news._names("SK이노베이션 증설", "SK"))
        self.assertFalse(news._names("반도체 테스트 거점", "테스"))
        self.assertTrue(news._names("우리금융그룹, AI 투자", "우리금융지주"))
        self.assertFalse(news._names("우리금융캐피탈 신상품", "우리금융지주"))

    def test_english_stock_name_is_searched_and_matched_in_korean(self):
        body = json.dumps({"items": [{"title": "네이버, AI 서비스 출시", "link": "https://a.example/1"}]}).encode()
        with patch("urllib.request.urlopen", return_value=io.BytesIO(body)) as opened:
            found = news.search_naver("NAVER AI", "i", "s", title_has="NAVER")
        self.assertEqual(len(found), 1)
        self.assertIn(urllib.parse.quote_plus("네이버 AI"), opened.call_args_list[0][0][0].full_url)

    def test_similar_headlines_keep_first_only(self):
        titles = ["삼성, 게이밍 모니터 6종 공개", "삼성, 게이밍 모니터 6종 선보여", "삼성, 반도체 공장 증설"]
        body = {"items": [{"title": x, "link": "https://example.com/a"} for x in titles]}
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(body).encode())):
            items = news.search_naver("삼성", "id", "secret", title_has="삼성")
        self.assertEqual([x["title"] for x in items], [titles[0], titles[2]])

    def test_routine_and_old_articles_only_fill_gaps(self):
        def item(title, year):
            return {"title": title, "link": "https://example.com/a",
                    "pubDate": f"Tue, 29 Dec {year} 10:00:00 +0900"}
        body = {"items": [item("삼성 주가 7만950원", 2999), item("삼성 반도체 공장 증설", 2000),
                          item("삼성, 로봇 신제품 공개", 2999)]}
        for count, expected in ((1, ["삼성, 로봇 신제품 공개"]),
                                (2, ["삼성 주가 7만950원", "삼성, 로봇 신제품 공개"])):
            with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(body).encode())):
                items = news.search_naver("삼성", "id", "secret", count=count, title_has="삼성")
            self.assertEqual([x["title"] for x in items], expected)

    def test_routine_words_inside_business_words_are_not_demoted(self):
        for title in ["수주가 급증", "발주가 늘었다", "우주가전 공개", "수상태양광 착공", "수상함 건조 계약", "마감재 신제품 출시"]:
            self.assertIsNone(news.ROUTINE.search(title), title)
        for title in ["삼성 주가 급등", "목표주가 상향", "장영실상 수상", "상한가 마감"]:
            self.assertIsNotNone(news.ROUTINE.search(title), title)

    def test_short_result_fetches_more_and_keeps_latest_order(self):
        def reply(day, link, title):
            item = {"title": "삼성 신제품", "link": link, "pubDate": f"{day} Dec 2999 10:00:00 +0900"}
            return io.BytesIO(json.dumps({"items": [dict(item, title=title)]}).encode())
        replies = [reply("01", "https://a.example/a", "삼성 반도체 착공"), reply("03", "https://a.example/b", "삼성, 로봇 공개"), OSError("limit")]
        with patch("urllib.request.urlopen", side_effect=replies) as opened:
            found = news.search_naver("삼성", "i", "s", sort="date", title_has="삼성")
        self.assertEqual([x["date"] for x in found], ["2999-12-03", "2999-12-01"])
        self.assertEqual(opened.call_count, 3)

    def test_word_like_company_names_need_their_business(self):
        self.assertTrue(news._about("대상", "대상, 김치 수출 확대", "청정원 종가"))
        self.assertFalse(news._about("대상", "MBC 연예대상 대상 수상", "방송인"))
        self.assertFalse(news._about("두산", "두산 베어스 새 외인 투수", ""))
        self.assertTrue(news._about("두산", "두산 로봇 CES 출격", ""))
        self.assertEqual(news.sent_query("대상", "대상"), "대상 청정원")
        self.assertEqual(news.sent_query("대상 식품", "대상"), "대상 식품")

    def test_multi_company_headlines_are_recognised(self):
        self.assertTrue(news._listed("전선주 강세…LS·가온전선·대원전선 상승", "대원전선"))
        self.assertFalse(news._listed("대원전선, AI·반도체·에너지 투자", "대원전선"))
        for title in ["전선 관련주 하락", "[인사] 대원전선"]:
            self.assertIsNotNone(news.WRAP.search(title), title)

    def test_route_status_codes(self):
        self.assertEqual(routes.news("  ").status_code, 400)
        self.assertEqual(routes.news("가" * 61).status_code, 400)
        with patch.object(news, "naver_keys", return_value=("", "")):
            self.assertEqual(routes.news("삼성").status_code, 503)
        with patch.object(news, "naver_keys", return_value=("id", "secret")):
            with patch.object(news, "search_naver", side_effect=OSError):
                self.assertEqual(routes.news("삼성").status_code, 502)
            with patch.object(news, "search_naver", return_value=[]) as search:
                response = routes.news("삼성")
                routes.news("삼성", "date")
                routes.news("삼성", "other", "삼성")
        self.assertEqual([c.kwargs["title_has"] for c in search.call_args_list], ["", "", "삼성"])
        self.assertEqual([c.kwargs["sort"] for c in search.call_args_list], ["sim", "date", "sim"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(json.loads(response.body), {"q": "삼성", "from": "naver", "items": []})


if __name__ == "__main__":
    unittest.main()
