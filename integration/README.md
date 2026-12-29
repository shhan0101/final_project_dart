# 매출 추출과 테마 매칭 V3

[match_run.py](match_run.py)가 실행 ID 하나의 고정 JSON을 읽어 [match_frozen](../theme_match_v3/scripts/theme_match/match_themes.py)에 회사별로 전달한다. 추출기와 별도 프로세스에서 동작하며 팀 DB, 별도 보고서 캐시, 평가 자료, 웹 서버를 사용하지 않는다.

## 실행

저장소 루트에서 실행한다. 첫 명령은 기존 배치의 입력만 검증한다. 나머지 두 명령은 유료 모델을 호출한다.

```powershell
.\run.cmd RUN_ID --themes-only
.\run.cmd RUN_ID --themes-only --live
.\run.cmd NEW_ID --fresh33 --live --themes
```

- `--themes`는 3차를 포함한다. `--etf --live`와 `--from30=OFFLINE_ID --live`에도 추가할 수 있다.
- `--themes-only`는 1~3차를 실행하지 않는다. 3차 대상 기업의 결과가 없거나 같은 실행 ID에 설정이 여러 개면 중단한다.
- 기존 추출기와 같은 프로젝트 루트의 환경 설정을 사용한다. `--key2`를 지정하면 두 번째 키를 선택한다.

추출 실행의 `--year 2026 --period H1` 같은 기간 설정은 고정된 cohort에서 읽어 테마 프롬프트와 설정에 기록한다. [31개 테마](../theme_match_v3/scripts/theme_match/themes31.json)를 메인과 서브테마에 사용하며 기타는 서브테마에서 제외한다.

## Supabase 최종 저장

현재 Supabase에는 [theme_v3.sql](theme_v3.sql)이 적용되어 있다. 새 환경에만 한 번 적용한다. 루트 환경 설정의 `SUPABASE_DB_URL`로 실행한다. 전용 역할은 세 테이블의 INSERT, 실행 테이블의 UPDATE와 세 테이블의 SELECT 권한 및 대응하는 RLS 정책이 필요하다. SQL은 공개 접근 정책을 만들지 않는다.

```powershell
.\run.cmd RUN_ID --themes-only --live --theme-db
```

새 추출에는 `--themes --live --theme-db`를 사용한다. 고정된 매출 입력은 보존하고 최종 테마 JSON 대신 DB에 저장한다. 이 옵션 없이 실행하면 기존 파일 저장을 유지한다. DB 저장은 AI 호출 원문을 보관하지 않는다.

- `financial.extraction_runs`에 실행 UUID, 추출 ID, 기간, 설정, 비용, 결과 해시와 기업별 검토 기록을 저장한다.
- `financial.segment_revenues`에 종목코드, 접수번호, 공시 해시, 전사 매출, 사업부·품목, 금액, 비중, 셀을 저장한다.
- `financial.segment_themes`에 메인·서브테마와 검증 결과, 근거를 저장한다. 매출과 테마의 공통 키는 `(run_id, company_code, segment_id)`다.

기업별로 커밋하며 재실행은 새 UUID를 만든다. 완료는 모든 기업의 처리 기록이 있다는 뜻이다. `company_manifest`의 review와 항목별 status, verdict를 확인한다. 웹과 공통 뷰는 완료된 실행 중 가장 최근 회계기간을 선택하고, 같은 기간은 마지막 완료 시각을 우선한다. 소규모 시험 실행도 이 조건을 만족할 수 있으므로 운영 DB에는 게시할 배치만 저장한다.

`financial.etf_purity_holdings`는 최신 공통 ETF 기준일의 종목별 기여도와 미분류 비중을 계산한다. `financial.etf_purity`는 이를 ETF별로 합산한다. 직접 근거가 검증된 메인 테마만 집계하고 기타와 미확보는 미분류로 표시한다. 신규 실행 전 순도는 NULL이다.

## 금융업

신규 ETF 실행의 cohort가 고정한 finance_source를 검증한다. 금융사는 일반 매출 탐색 없이 검산된 사업부별 항목(finance_segment) 또는 단일 추정 항목(finance_single)을 V3로 전달한다. 금액을 확보하지 못한 기업의 비중 100%는 기업 전체를 하나로 간주한 추정이다. 전사 금액 근거와 조정액은 실행 기록에 보관한다. 기존 finance_source가 없는 실행에는 소급 적용하지 않는다.

## 전달 기준

1. 고정된 DART 실행의 기간(FY·Q1·H1·Q3), 설정, 대상 기업과 접수번호, 2차 회사별 결과와 묶음, 3차 원본 연결, XML 해시를 확인한다. 전사 구성비 합계는 1에서 절대 오차 1e-10까지 허용한다.
2. 사업부는 3차 `composition.groups[].parts[]`를 사용한다. 세부 항목을 채택하면 상위 금액을 중복 집계하지 않는다. 세부 항목이 없으면 사업부를 한 번만 전달한다. 미분류 잔여는 비중을 보존하고 기타·unknown으로 기록한다.
3. 제품·혼합표는 2차에서 검산된 `projection`의 합계와 반올림 허용치를 확인하고 조정을 제외한 구성비를 쓴다. 복구 건은 기존 사업부 검산을 재현한다. 검토, 누락, 비중 오류는 확정하지 않는다.
4. V3의 31개 정의와 경계, 메인 테마 5단계 판단 규칙을 사용한다. 비중 1% 미만인 항목은 세부 품목도 기타로 둔다. 검산된 금액과 비중을 함께 전달한다. 원화는 원과 억원으로, 외화는 원래 통화로 표시한다. 근거 검증에 실패하면 메인 테마는 유지하고 관계는 unknown으로 기록하며 인용과 서브테마를 제외한다.
5. 실행마다 `PIPELINE33/RUN_ID/themes/<새 ID>/` 아래 설정, 기업별 입력·호출·매핑, 최종 `frozen-<SHA256>.json`을 쓴다. 원본 금액과 전사 비중은 별도 필드다. 추출 결과 및 기존 30개사 실험 파일을 수정하지 않는다.

기업별 첫 응답에서 누락된 ID만 한 번 더 요청한다. 기존 답은 덮어쓰지 않는다. 재질문 후에도 빠진 항목은 기타·unknown으로 남긴다. 기존 배치는 누적 250회 또는 추정 비용 1달러에서 추가 호출을 중지한다. 편입 명단을 고정한 ETF 배치는 처리 대상 기업당 최대 2회, 최대 호출 수 250회당 1달러를 올림한 한도를 적용한다. 이는 테마 매칭만의 호출 전 추정 기준이다. 오프라인 검증은 첫 요청 구성까지만 수행한다.
