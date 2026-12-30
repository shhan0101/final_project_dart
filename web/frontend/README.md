# ETF 탐색기

루트에서 `.\run_web.cmd`를 실행하면 [백엔드](../backend/)가 public 폴더를 함께 제공한다. 서비스명은 public/config.js의 brand 배열에서 변경한다. 두 번째 문자열은 로고 강조색으로 표시한다.

- index.html, a.css, site.css는 제공된 A안의 화면 구조와 반응형 스타일을 사용한다.
- api.js가 최신 조회 결과를 화면 형식으로 바꾼다. 종목 근거 문장은 상세 창에서 요청한다.
- app.js가 검색과 정렬, ETF 비교 탭(#/compare), 유사 ETF, 종목별 공시, 순도 이력, 내 ETF 점검, 테마 바구니를 표시한다.
- 개인 ETF 입력과 바구니 설정은 브라우저의 로컬 저장소에 남는다. 구성 종목의 '이유'를 펼치면 버튼을 누를 때만 /api/news에서 네이버 뉴스 목록을 불러온다(키는 [백엔드 설명](../backend/README.md) 참고).

V3에는 부분 연관 비중이 없어 직접 매출 기준으로 고정했다. 원본 HTML에 내장된 순도 데이터는 사용하지 않는다. ETF 브랜드 로고는 public/logos, KRX 시가총액·거래대금 선정 자료는 public/screen.json 고정 파일이며 KRX를 자동 조회하지 않는다. 테마 바구니의 재무 지표는 financial.company_financials의 2026년 3분기 값을 쓴다.