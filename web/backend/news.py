"""'관련 기사' 버튼용 네이버 뉴스 검색.

결과를 저장하지 않고(캐시 없음) AI에 넣지 않으며, 제목·원문 링크·발췌문·날짜는 <b> 태그만 지운 채 전달한다.
title_has를 주면 제목에 그 회사명이 있는 기사만 남기고(시황·종목 나열 기사 줄이기),
제목이나 발췌문이 많이 겹치는 기사는 앞선 하나만 남긴다.
6개월이 지난 기사와 시세·행사 소식은 지우지 않고, 다른 기사가 모자랄 때만 채운다.
"""
import email.utils
import html
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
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


# 기사 제목이 종목명과 다른 이름(한글 표기·약칭)을 주로 쓰는 회사. 이 이름으로 검색하고 제목에서도 인정한다.
ALIASES = {"NAVER": "네이버", "LS ELECTRIC": "LS일렉트릭", "POSCO홀딩스": "포스코홀딩스",
           "POSCO인터내셔널": "포스코인터내셔널", "POSCO DX": "포스코DX",
           "LG에너지솔루션": "LG엔솔", "한국타이어앤테크놀로지": "한국타이어",
           "우리금융지주": "우리금융", "하나금융지주": "하나금융", "메리츠금융지주": "메리츠금융",
           "BNK금융지주": "BNK금융", "JB금융지주": "JB금융", "인제니아테라퓨틱스(Reg.S)": "인제니아테라퓨틱스"}

# 회사명이 일반 단어·지명·사람 이름과 같은 곳. (이 업종 단어, 회사 최신 기사를 찾을 때 덧붙일 검색어)
# 제목이나 발췌문에 업종 단어가 있어야 그 회사 기사로 본다. 2026-12에 제목을 직접 확인한 회사만 넣었다.
HOMONYMS = {"대상": ("청정원|종가|식품|라이신|임정배", "청정원"), "나노": ("SCR|탈질|촉매", "SCR"),
            "보령": ("제약|카나브|항암|신약", "제약"), "동서": ("동서식품|커피|맥심|배당", "동서식품"),
            "우진": ("원전|원자력|계측|센서", "원전"), "백산": ("피혁|인조가죽|지분|주식", "피혁"),
            "제우스": ("반도체|세정|로봇|장비", "반도체"), "대창": ("황동|신동|구리|자사주|부스바", "황동"),
            "파두": ("SSD|반도체|컨트롤러", "SSD"),
            "삼현": ("모션|모터|액추에이터|감속기|방산|로봇|창원", "모터"),
            # 지주사 CJ는 제목이 'CJ 4DPLEX' 같은 계열사 기사에도 걸린다.
            "CJ": ("지주|이재현|CJ그룹|배당|올리브영", "지주"),
            "LG": ("지주|구광모|㈜LG|배당|자사주", "지주"), "SK": ("지주|최태원|SK㈜|배당|자사주", "지주"),
            "DB": ("지주|DB그룹|DB Inc|김남호|김준기|배당|자사주|지분", "지주"),
            "NC": ("게임|엔씨|리니지|아이온|MMORPG|신작", "게임"), "원": ("장현국|게임|위믹스|블록체인", "장현국"),
            "대덕": ("대덕전자|지주|지분|배당|와이솔", "지분"), "DSR": ("와이어|로프|선재|DSR제강|자사주|배당|지분", "와이어"),
            "나무가": ("카메라|모듈|전장|자사주|영업|주식", "카메라"), "우리로": ("광통신|광분배기|양자|주가|자사주|네트워크", "광통신"),
            "미코": ("세라믹|SOFC|연료전지|반도체|코미코|지분|계열", "세라믹"), "한진": ("택배|물류|항만|지분|배당|노삼석", "물류")}
# 제목이나 발췌문에 이 말이 있으면 다른 대상(운동단·시상식·가수)의 기사로 본다.
SPORTS = ("야구|KBO|구단|투수|타자|타율|FA 시장|마이너리그|시구|[0-9]+승|이글스|베어스|트윈스|타이거즈|위즈|"
          "배구|V리그|KOVO|연승|프로농구|KBL|탁구|블로킹|득점|연패")
OTHER_TOPIC = {name: SPORTS for name in ("한화", "두산", "LG", "KT", "기아", "대한항공", "SK",
                                          "한국전력", "삼성화재", "현대건설", "기업은행")}
OTHER_TOPIC.update({"한화": SPORTS + "|특별전", "대한항공": SPORTS + "|사령탑|코치", "다날": "어워즈", "머큐리": "프레디"})


def _about(name, title, desc):
    """제목에 회사명이 있어도 다른 뜻으로 쓴 기사는 뺀다."""
    if name in HOMONYMS and not re.search(HOMONYMS[name][0], f"{title} {desc}"):
        return False
    return not (name in OTHER_TOPIC and re.search(OTHER_TOPIC[name], f"{title} {desc}"))


def _names(title, name):
    """제목에 회사명이 있는지 본다. 'SK하이닉스'의 SK, '테스트'의 테스처럼 다른 말의 일부면 제외한다."""
    # 앞에는 글자·숫자가 없어야 하고, 뒤에는 조사까지만 붙을 수 있다.
    # 금융지주는 제목에 'OO금융그룹'으로 쓰는 일이 많아 '금융' 뒤의 '그룹'은 같은 회사로 본다.
    either = "|".join(re.escape(n.casefold()) + ("(?:그룹)?" if n.endswith("금융") else "")
                      for n in (name, ALIASES.get(name)) if n)
    return re.search(rf"(?<![0-9a-z가-힣])(?:{either})"
                     r"(?:은|는|이|가|의|도|를|을|와|과|에|에서|로|으로)?(?![0-9a-z가-힣])",
                     title.casefold()) is not None


# 제목만 보고 판단한다: 시세·수급, 평판 조사, 퀴즈·채용, 기부·봉사·시상처럼 사업 내용이 아닌 소식.
# '수주가·발주가', '수상태양광·수상함', '마감재', '합성금속'처럼 다른 말의 일부인 경우는 걸리지 않게 앞뒤를 본다.
ROUTINE = re.compile(
    r"(?<![가-힣])주가|목표주가|\d만\d*원|\d,\d{3}원|\d%(대)?\s*(↑|↓|상승|하락|급등|급락|반등|강세|약세|도약)|상한가|하한가|특징주|"
    r"코스피|코스닥|마감(?!재|용|공사)|순매수|순매도|브랜드\s?평판|퀴즈|정답|채용|연봉|(?<![가-힣])(?:기부|성금)|기탁|봉사|표창|"
    r"(?<![가-힣])수상(?!태양|풍력|함|레저|교통|택시)|"
    r"자율준수|가족친화|Who ?[Ii]s")


# 여러 종목의 등락을 모아 쓴 기사와 인사·부고.
WRAP = re.compile(r"관련주|혼조|회전율|일제히\s?(?:상승|하락|강세|약세)|(?:강세|약세|상승|하락)\s?마감|급등락|\[인사\]|\[부고\]| 外(?:\s|$)")


def _listed(title, name):
    """회사명이 '·'로 이은 셋 이상의 나열 속에 있으면 그 회사를 다룬 기사로 보기 어렵다."""
    chains = re.findall(r"(?:[^\s·,…\[\]'\"]+[·ㆍ]){2,}[^\s·,…\[\]'\"]+", title)
    names = [n for n in (name, ALIASES.get(name)) if n]
    return any(n in chain for chain in chains for n in names)


def _grams(value, name):
    value = value.casefold()
    for n in (name, ALIASES.get(name)):
        if n:
            value = value.replace(n.casefold(), "")
    letters = re.sub(r"[^0-9a-z가-힣]", "", value)
    return {letters[i:i + 2] for i in range(len(letters) - 1)}


def _overlap(a, b):
    # 두 글자 조각이 짧은 쪽 기준으로 얼마나 겹치는지.
    return len(a & b) / max(1, min(len(a), len(b)))


def sent_query(query, name):
    """실제로 네이버에 보내는 검색어. 화면에도 이 값을 보여준다."""
    if query == name and name in HOMONYMS:
        return f"{name} {HOMONYMS[name][1]}"
    return query.replace(name, ALIASES[name]) if name in ALIASES else query


def search_naver(query, client_id, client_secret, count=4, sort="sim", title_has=""):
    query = sent_query(query, title_has)

    def fetch(q, order, start):
        # 거를 때는 한 번에 받을 수 있는 최대 100건에서 고른다.
        url = NAVER_URL + "?" + urllib.parse.urlencode(
            {"query": q, "display": 100 if title_has else count, "start": start, "sort": order})
        request = urllib.request.Request(
            url, headers={HEADER_ID: client_id, HEADER_SECRET: client_secret, "User-Agent": "ThemeLens"})
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8", "ignore")).get("items", [])

    candidates, links = [], set()

    def add(found):
        earlier = set(links)  # 앞선 요청에서 받은 기사는 다시 넣지 않는다.
        for item in found:
            link = (item.get("originallink") or item.get("link") or "").strip()
            if not re.match(r"https?://", link) or link in earlier:
                continue
            title = _text(item.get("title"))
            desc = _text(item.get("description"))
            if title_has and not (_names(title, title_has) and _about(title_has, title, desc)):
                continue
            links.add(link)
            # 매체명 필드가 없어 원문 주소의 도메인을 쓴다.
            source = (urllib.parse.urlparse(link).hostname or "").removeprefix("www.")
            candidates.append({"title": title, "source": source, "date": _date(item.get("pubDate")),
                               "link": link, "desc": desc})

    add(fetch(query, sort, 1))
    if not title_has:
        return candidates[:count]
    picked = _pick(candidates, count, title_has)
    # 모자랄 때만 더 받는다. 최신순 검색은 느슨하게 맞은 기사로 첫 100건이 차는 일이 있다.
    name = ALIASES.get(title_has, title_has)
    more = [(query.replace(name, f'"{name}"'), sort, 1), (query, "sim" if sort == "date" else "date", 1)]
    more += [(query, sort, start) for start in (101, 201, 301, 401)]
    for request_args in more:
        if len(picked) >= count:
            break
        try:
            add(fetch(*request_args))
        except (OSError, ValueError):
            break  # 추가 요청이 실패하면 받은 것만 보여준다.
        picked = _pick(candidates, count, title_has)
    if sort == "date":
        picked.sort(key=lambda x: x["date"], reverse=True)
    return picked


def _pick(candidates, count, name):
    """최근 6개월의 사업 소식을 먼저 고르고, 고른 것은 받은 순서(최신순·관련도순)대로 돌려준다."""
    cutoff = (datetime.now(KST) - timedelta(days=183)).strftime("%Y-%m-%d")
    order = sorted(range(len(candidates)), key=lambda i: (
        candidates[i]["date"] < cutoff,
        bool(ROUTINE.search(candidates[i]["title"]) or WRAP.search(candidates[i]["title"])
             or _listed(candidates[i]["title"], name))))
    chosen, seen = [], []
    for i in order:
        # 기준값 0.4 / 0.6은 채점 표본에 없는 회사의 제목을 보고 정했다.
        head, body = _grams(candidates[i]["title"], name), _grams(candidates[i]["desc"], name)
        if any(_overlap(head, h) >= 0.4 or _overlap(body, d) >= 0.6 for h, d in seen):
            continue
        seen.append((head, body))
        chosen.append(i)
        if len(chosen) == count:
            break
    return [candidates[i] for i in sorted(chosen)]
