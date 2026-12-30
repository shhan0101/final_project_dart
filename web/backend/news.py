"""'관련 기사' 버튼용 네이버 뉴스 검색.

네이버 검색 API 약관에 맞춰 결과를 저장하지 않고(캐시 없음), 제목·원문 링크·발췌문·날짜를
<b> 태그만 지운 채 그대로 전달하며, AI에 넣지 않는다.
"""
import email.utils
import html
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import timedelta, timezone
from pathlib import Path

from dotenv import dotenv_values

# NAVER API HUB 뉴스 검색. 네이버 개발자센터 키를 쓰려면 주소와 헤더 이름을 바꾼다.
NAVER_URL = "https://naverapihub.apigw.ntruss.com/search/v1/news"
HEADER_ID, HEADER_SECRET = "X-NCP-APIGW-API-KEY-ID", "X-NCP-APIGW-API-KEY"
KST = timezone(timedelta(hours=9))


def naver_keys():
    """환경 변수를 우선하고, 없으면 저장소 루트의 .env를 읽는다."""
    env = dotenv_values(Path(__file__).resolve().parents[2] / ".env", interpolate=False)
    return tuple((os.environ.get(k) or env.get(k) or "").strip()
                 for k in ("NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET"))


def _text(value):
    return html.unescape(re.sub(r"</?b>", "", value or "")).strip()


def _date(value):
    try:
        return email.utils.parsedate_to_datetime(value).astimezone(KST).strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return ""


def search_naver(query, client_id, client_secret, count=4, sort="sim"):
    url = NAVER_URL + "?" + urllib.parse.urlencode(
        {"query": query, "display": count, "start": 1, "sort": sort})
    request = urllib.request.Request(
        url, headers={HEADER_ID: client_id, HEADER_SECRET: client_secret, "User-Agent": "ThemeLens"})
    with urllib.request.urlopen(request, timeout=15) as response:
        found = json.loads(response.read().decode("utf-8", "ignore")).get("items", [])
    items = []
    for item in found[:count]:
        link = (item.get("originallink") or item.get("link") or "").strip()
        if not re.match(r"https?://", link):
            continue
        # 매체명 필드가 없어 원문 주소의 도메인을 쓴다.
        source = (urllib.parse.urlparse(link).hostname or "").removeprefix("www.")
        items.append({"title": _text(item.get("title")), "source": source,
                      "date": _date(item.get("pubDate")), "link": link,
                      "desc": _text(item.get("description"))})
    return items
