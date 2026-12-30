# ETF 테마 순도 API

루트의 `.env`에 SUPABASE_DB_URL을 설정하고 Python 3.12 가상환경에 requirements.txt의 의존성을 설치한다. 루트에서 `.\run_web.cmd`를 실행하고 [로컬 사이트](http://127.0.0.1:8787/)를 연다. 외부 배포용 인증은 구현하지 않았다.

- main.py에서 시작할 때 읽기 전용 트랜잭션으로 한 번 조회한다. 데이터를 갱신하려면 서버를 재시작한다.
- routes.py가 요청을 처리하고 schemas.py가 응답 구조를 정의한다.
- service.py가 공시 매출 비중, ETF 편입 내역, 일별 종가를 결합한다. 서브테마는 집계하지 않는다.
- 테마 바구니의 영업이익률·부채비율·PBR은 financial.company_financials의 2026-09 값으로 계산한다. 웹 계정에 이 테이블의 조회 권한이 필요하다.
- repository.py가 최신 공통 기준일까지 최대 30일의 편입 내역과 가장 최근 기간의 완료된 추출 결과를 읽는다. 웹 요청은 추출 배치나 AI를 호출하지 않는다.

- 관련 기사 버튼은 news.py가 네이버 뉴스 검색 API를 대신 호출한다. 루트 `.env`의 NAVER_CLIENT_ID, NAVER_CLIENT_SECRET(NAVER API HUB 키)을 쓰며, 없으면 기사 대신 안내가 나온다. 결과는 저장하지 않고 AI에 넣지 않는다. 두 버튼은 100건을 받아 제목에 회사명이 있는 기사만 골라 비슷한 기사는 하나만 남기고 최대 4건 보여준다. 주가·행사 소식과 6개월 지난 기사, 여러 종목을 나열한 기사는 다른 기사가 모자랄 때만 채운다. 4건이 안 되면 따옴표 검색·다른 정렬·다음 쪽을 더 받는다(버튼 한 번에 최대 7번 호출). 영문 종목명·약칭(ALIASES), 일반 단어와 같은 회사명(HOMONYMS), 야구단 같은 다른 대상(OTHER_TOPIC)은 news.py의 목록으로 처리하며 직접 확인한 회사만 들어 있다(네이버 약관의 결과 가공 제한에 해당하는지는 확인하지 않았다). 네이버 개발자센터 키는 news.py의 주소와 헤더 이름을 바꿔야 한다.

| GET 경로 | 용도 |
|---|---|
| /api/explorer | 기준일, 실행 버전, ETF 구성과 테마별 기여, 공시 분류 |
| /api/companies/{code}/evidence | 종목별 공시 접수번호와 근거 문장 |
| /api/history | 동일한 매출 비중으로 날짜별 편입 변화를 계산한 이력 |
| /api/basket | 테마별 매출 비중과 종가, 시가총액, 거래대금 |
| /api/news?q= | 네이버 뉴스 검색 결과 최대 4건 (기본 관련도순, sort=date면 최신순, name을 주면 제목에 그 말이 있는 기사만) |
| /api/etfs | 기존 통합 테마 기여 합계와 커버리지 |
| /api/etfs/{code} | 기존 편입 종목 상세 |

화면은 /api/explorer의 테마별 직접 기여 합계를 주식 편입 합계로 나눠 순도를 계산한다. 기존 /api/etfs의 purity는 주식 편입 합계로 다시 나누기 전의 복합 테마 합산 기여도다. 미확인 매출은 직접 기여에서 제외한다. 순도 대상이 포함인 ETF만 순위에 넣는다.

테스트는 루트에서 가상환경의 Python으로 `python -m unittest web.backend.test_themes web.backend.test_service web.backend.test_news`를 실행한다.