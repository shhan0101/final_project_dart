# ETF 프로젝트 · Supabase 공동 작업 안내

2026-12-15 확인 기준으로 공유 프로젝트 lg_cns_final_dart_project의 financial 스키마에 재무 테이블 5개가 이미 있고 모두 0행입니다. public에는 기본 테이블이 없습니다. 재무 테이블 생성 SQL을 다시 실행할 필요가 없습니다. 아직 검증되지 않은 엑셀 추출 결과는 업로드하지 않습니다.

## 내 PC에서 접속하기

1. 프로젝트 관리자에게 담당 작업에 필요한 DB 계정을 요청합니다. 대시보드 초대와 PostgreSQL 계정은 별개입니다. 공용 관리자 비밀번호를 공유하지 않습니다.
2. [프로젝트](https://supabase.com/dashboard/project/cycswufomxgyattojcze)의 Connect → Direct → Session pooler에서 포트 5432 주소를 확인합니다. 개인 DB 계정을 쓰면 사용자명에서 postgres 부분만 본인의 DB 역할명으로 바꿉니다. 점 뒤 프로젝트 ID는 유지합니다.
3. 작업 폴더의 .gitignore에 .env를 추가합니다. .env에 아래 한 줄을 추가하고 각 자리표시자를 실제 값으로 바꿉니다. 비밀번호를 감싸는 대괄호는 제거합니다. 비밀번호 안의 /는 %2F, @는 %40, #은 %23으로 한 번만 인코딩합니다. 주소나 .env는 채팅, Git, 공유 ZIP에 넣지 않습니다.

~~~dotenv
SUPABASE_DB_URL=postgresql://ROLE.PROJECT_REF:ENCODED_PASSWORD@POOLER_HOST:5432/postgres
~~~

4. check_connection.py를 .env와 같은 폴더에 두고 그 폴더의 터미널에서 실행합니다.

~~~sh
python -m pip install "psycopg[binary]" python-dotenv
python check_connection.py
~~~

연결 성공 후 권한이 있는 테이블 이름만 출력합니다. 목록이 비어 있으면 프로젝트와 권한을 확인하세요. 조회 전용 계정은 RLS 정책에 따라 행 조회가 제한될 수 있습니다. 대시보드에서는 Table Editor에서 financial을 선택합니다.

## 담당별 업로드 순서

**ETF 담당**은 ETF 테이블의 위치와 이름을 먼저 팀에 공유합니다. ETF 분류, 목록, 구성종목 CSV는 ETF 담당 영역에 올립니다. 날짜별 구성종목 중복 기준은 기준일·etf_code·ticker 조합을 권장합니다. ETF 파일의 company_code를 문자열로 유지합니다. 예를 들어 삼성전자우는 ticker가 005935이고 company_code는 005930입니다.

**재무 담당**은 아래 순서로 검증된 자료만 올립니다. ETF 편입 기업 765개가 최초 대상입니다. 새로 받은 파일의 기업 수는 달라질 수 있습니다.

| 순서 | financial 테이블 | 연결 기준 |
|---|---|---|
| 1 | companies | company_code 6자리로 한 기업 한 행. corp_code는 DART 8자리 |
| 2 | dart_filings | receipt_no 14자리와 company_code |
| 3 | company_financials | company_code와 기간·범위·출처. 공시 미연결 시 receipt_no는 NULL |
| 4 | business_segments | 매출 추출 검증 후 financial_id에 company_financials.id 사용 |
| 5 | segment_themes | 분류기 완성 후 segment_id에 business_segments.id 사용 |

재무 기간은 분기 YYYY-MM, 연간 YYYY로 통일합니다. 금액은 원, 비율은 0~1입니다. 미확인 값은 NULL로 남깁니다. 자동 생성 ID를 쓰면 하위 행 저장 전에 RETURNING id로 값을 받습니다. 재실행 시에는 기존 ID를 유지해 중복을 방지합니다.

## 자동화 도구에 전달할 첫 요청

> .env의 SUPABASE_DB_URL로 읽기 전용 접속해 줘. 접속 정보는 출력하지 말고 내 담당 테이블의 실제 컬럼과 기본키를 확인해 줘. CSV에서 누락·중복과 예상 추가 건수를 먼저 보고하고 DB에는 아직 쓰지 마.

업로드 시에는 대상 테이블과 파일을 명시하고 한 트랜잭션으로 저장한 뒤 건수를 대조합니다. 다른 담당자의 테이블은 변경하지 않습니다. 소량 CSV는 Table Editor에서 대상 테이블 → Insert → Import Data from CSV로 올릴 수도 있습니다.

## 두 데이터 연결 예시

ETF 테이블 생성 후 아래 public.theme_etf_holdings를 실제 이름으로 교체합니다. LEFT JOIN으로 재무정보가 없는 종목도 남깁니다.

~~~sql
SELECT h.etf_code, h.ticker, h.company_code, c.company_name
FROM public.theme_etf_holdings h
LEFT JOIN financial.companies c ON c.company_code = h.company_code
LIMIT 20;
~~~

[접속 방법](https://supabase.com/docs/guides/database/connecting-to-postgres) · [CSV 가져오기](https://supabase.com/docs/guides/database/import-data)
