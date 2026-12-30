import io
import json
import unittest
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
        titles = ["시황 요약", "s-oil 공시", "S-Oil 투자", "S-OIL 증설"]
        body = {"items": [{"title": x, "link": "https://example.com/a", "description": "S-Oil"} for x in titles]}
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(body).encode())) as opened:
            items = news.search_naver("S-Oil", "id", "secret", count=2, title_has="S-Oil")
        self.assertEqual([x["title"] for x in items], ["s-oil 공시", "S-Oil 투자"])
        self.assertIn("display=100", opened.call_args.args[0].full_url)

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
