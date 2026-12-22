# ETF 팀 공동 Supabase 설정

팀 ETF 자료와 기업 재무자료를 한 프로젝트에서 관리한다. 이번 작업은 재무 담당의 빈 테이블 5개만 만든다. 기존 ETF 테이블이나 데이터는 변경하지 않는다.

## 프로젝트 관리자 한 명이 최초 1회 실행

1. [대시보드](https://supabase.com/dashboard)에서 기존 팀 프로젝트를 선택한다. 팀 프로젝트가 아직 없을 때만 New project로 하나 만든다.
2. 조직의 Team 설정에서 작업할 팀원의 이메일로 초대한다. 각자 본인 계정으로 접속한다. 비밀번호나 API 키를 단체 채팅에 올릴 필요가 없다. [팀 권한 안내](https://supabase.com/docs/guides/platform/access-control)
3. 프로젝트의 SQL Editor에서 새 쿼리를 열고 아래 쿼리만 먼저 실행한다.

~~~sql
SELECT schema_name FROM information_schema.schemata
WHERE schema_name = 'financial';
~~~

4. 결과가 0행이면 새 쿼리에 01_create_tables.sql 전체를 붙여넣고 Run을 누른다. 이미 financial이 있으면 실행을 멈추고 기존 소유자와 테이블 목록을 확인한다. 이 스크립트는 기존 스키마를 덮어쓰지 않는다.
5. 결과에 아래 5개 이름이 보이는지 확인한다. Table Editor에서 스키마 선택을 public에서 financial로 바꾼다. 최초에는 모두 0행이다. [테이블 생성 안내](https://supabase.com/docs/guides/database/tables)

## 데이터가 준비된 뒤

| 순서 | financial 테이블 | 올릴 내용 |
|---|---|---|
| 1 | companies | ETF 구성 기업만 company_code별 한 행. 회사명, 시장, 확인된 DART 고유번호 |
| 2 | dart_filings | 확인한 공시 접수번호별 한 행. 공시가 없어도 기업은 유지 |
| 3 | company_financials | 기업·기간·회계 범위·출처별 재무정보. 공시 연결 전 receipt_no는 NULL |
| 4 | business_segments | 추출기 검증 후 financial_id로 재무 행 연결 |
| 5 | segment_themes | 분류기 검증 후 segment_id로 사업부 행 연결 |

작은 CSV는 Table Editor에서 해당 테이블을 열고 Insert → Import Data from CSV를 선택한다. UTF-8 CSV의 첫 줄을 SQL의 영문 컬럼명과 맞추고 미리보기에서 코드의 앞자리 0을 확인한다. 기본값을 쓰는 컬럼은 CSV에서 생략한다. 재무·사업부 ID를 자동 생성한 경우 부모 테이블의 실제 id를 조회해 자식 CSV에 넣는다. 일괄 업로드 시 두 파일에서 같은 고유 ID를 미리 지정해도 된다. [CSV 업로드 안내](https://supabase.com/docs/guides/database/import-data)

코드는 문자열, 금액은 원, 비율은 0~1로 통일한다. 미확인 비율은 NULL로 둔다. 분기 period는 YYYY-MM, 연간은 YYYY로 구분한다. scope는 CONSOLIDATED, SEPARATE, UNKNOWN 중 하나로 맞춘다. 과거 실험용 CSV는 올리지 않는다.

## ETF 담당과 연결

ETF 담당은 같은 프로젝트에서 기존 ETF 테이블을 사용한다. ETF 원본을 재무 테이블에 넣지 않는다. ETF 보유 내역의 ticker는 유지하고 company_code로 회사를 찾는다. 삼성전자우의 ticker는 005935, 회사 코드는 005930이다. 아래 예시는 실제 ETF 스키마와 테이블명이 일치할 때만 사용한다.

~~~sql
SELECT h.etf_code, h.ticker, h.company_code, c.company_name
FROM public.theme_etf_holdings AS h
LEFT JOIN financial.companies AS c ON c.company_code = h.company_code
LIMIT 20;
~~~

이 설정은 대시보드 작업용이다. 앱용 Data API에 financial을 노출하거나 읽기·쓰기 정책을 추가하지 않는다. 앱 연동 시 접근 대상과 권한을 따로 정한다. [사용자 정의 스키마 안내](https://supabase.com/docs/guides/api/using-custom-schemas)
