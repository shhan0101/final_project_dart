# 파이프라인

기본 경로는 `run.cmd → revenue_extraction/run_pipeline33.py`다. 1차와 2차를 정해진 순서로 진행하고 실행 옵션에 따라 3차와 테마 매칭을 연결한다. [멀티에이전트 실험](../experiments/multi_agent/README.md)은 별도 모듈에서 실행한다.

## 오프라인 회귀 테스트

ETF 스캐너를 가져오면 해당 프로세스 전체에 공시 파일 및 소켓 접근 제한이 설치된다. 로컬 MCP와 과거 추출 결과 재생 테스트에 이 제한이 전파되지 않도록 다음 두 명령으로 분리한다.

```powershell
$py = ".\experiments\segments\.venv\Scripts\python.exe"
& $py -B -X utf8 -m pytest -q revenue_extraction --ignore=revenue_extraction/test_reporting_revenue.py --ignore=revenue_extraction/test_discontinued.py --ignore=revenue_extraction/test_discontinued_gate.py
& $py -B -X utf8 -m pytest -q revenue_extraction/test_reporting_revenue.py revenue_extraction/test_discontinued.py revenue_extraction/test_discontinued_gate.py
```

## 실행 시 기간 지정

`--year`는 보고 대상 연도다. 12월 결산 기준으로 `--period Q1`은 1~3월, `H1`은 1~6월, `Q3`는 1~9월, `FY`는 연간이다. 두 인자는 함께 지정한다. 실행마다 새 ID를 쓴다.

```powershell
.\run.cmd CHECK_FY --year 2025 --period FY --first10
.\run.cmd LIVE_H1 --year 2026 --period H1 --first10 --live --themes
.\run.cmd LIVE_H1 --themes-only
```

첫 명령은 오프라인으로 공시를 선택하고 추출 입력을 준비한다. 둘째는 유료 모델로 1·2차와 조건부 3차, 31개 테마 매칭까지 수행한다. 셋째는 저장된 기간으로 테마 입력을 검증한다. `--themes-only --live`는 기존 매출 결과를 유지하고 테마만 새로 실행한다. `--themes-only`, `--from30`, 기존 실행 재생은 원래 실행의 기간을 읽는다.

기간을 지정하면 기본 대상은 기존 33개사다. `--first10`은 앞 10개사, `--etf`는 ETF_202609 명단이다. DART 색인의 종목코드, 결산기, 보고서 종류로 본문을 고르고 원문 해시와 전사 매출 기간을 확인한다. 33개사 모드에서 공시가 없거나 중복되면 중단한다. ETF의 2026년 9월 외 기간은 해당 시점의 공시를 다시 읽고 공시나 양수 매출이 없는 종목을 보류한다. 기간을 생략한 신규 실행은 2026년 3분기다.

## 4종 보고서 진단

기존 33개사 명단 앞 10개사를 대상으로 [period_probe.py](../revenue_extraction/period_probe.py)를 기간마다 새 프로세스에서 실행한다. `fy`는 2025년 연간, `q1`, `h1`, `q3`는 2026년 3월, 6월, 9월 누적이다. 실행 ID를 기간마다 다르게 둔다.

```powershell
.\experiments\segments\.venv\Scripts\python.exe -B -X utf8 revenue_extraction/period_probe.py CHECK_H1 h1
.\experiments\segments\.venv\Scripts\python.exe -B -X utf8 revenue_extraction/period_probe.py NEW_H1 h1 --live
```

첫 명령은 오프라인으로 공시 색인과 원문 해시, 전사 매출 태그를 확인한다. 두 번째는 유료 1·2차와 조건부 3차까지 수행한다. 결과는 `PIPELINE33/실행ID`에 보존한다. 위의 기간 지정 실행과 별도로 유지하는 고정 표본 진단이다.

`run.cmd`의 1차 원표 선택과 2차 세부매출 추출은 [공통 호출 모듈](../revenue_extraction/extraction_llm.py)에서 LangChain의 `ChatOpenAI`로 OpenAI Responses API를 호출한다. 1차 선택·재선택과 2차 기업별 처리 흐름은 LangGraph가 제어한다. 2차 귀속 검토에서 모델이 추가 공시를 요청하면 Python MCP 클라이언트가 해당 공시의 3·4절을 가져온다. 3차 통합은 Python으로 수행한다.

## 테마 매칭 V3 직접 연결

통신 오류로 중단된 2차 기업이 있으면 `revenue_extraction/retry_connections.py NEW_ID SOURCE_ID --live`로 기존 실행을 보존하고 해당 기업만 다시 처리할 수 있다. DART 명단을 고정한 실행만 지원하며 3차 검산과 테마 저장은 별도 단계다. 최신 명단 DB 모드에서 V3는 독립된 기업 5개까지 병렬 처리하고 DB 기록은 순서대로 수행한다.

실행 폴더에 Supabase 편입 기준일과 종목별 코드·이름을 고정한 `holdings-<SHA256>.json`이 있는 경우 `--etf`는 해당 명단을 사용한다. 기간별 DART 본문과 대조한 결과는 `routes-<SHA256>.json`에 남긴다. `cohort`에는 두 파일명, 기준일, 일반 기업 목록과 금융·제외 코드를 기록한다. 명단이나 보고 기간이 바뀌면 새 실행 ID를 사용한다. 명단이 없는 기존 모드는 9월 기준을 유지한다.

최종 테마 결과는 기본적으로 파일에 저장한다. [V3 전용 테이블 설치](../integration/README.md) 후 유료 테마 실행에 `--theme-db`를 추가하면 기존 추출 입력을 보존하고 최종 결과를 Supabase에 저장한다.

3차 비중 계산에서 음수 사업부나 0 이하 분모가 확인되면 `weight_review/<종목코드>/held-*.json`에 근거를 고정한다. 해당 기업은 테마 결과에 검토 사유와 빈 항목 목록을 남긴다.

기존 33개사 중 명단 앞 10개사만 새로 실행하려면 `.\run.cmd NEW_ID --fresh33 --first10 --live --themes`를 사용한다. 기존 응답은 재사용하지 않으며 대상과 순서를 새 실행의 cohort에 고정한다.

추출만 실행하는 기존 명령은 그대로 쓴다. 유료 실행에 `--themes`를 추가하면 3차까지 수행하고 고정한 결과를 테마 매칭으로 전달한다. 예를 들어 `.\run.cmd NEW_ID --fresh33 --live --themes`로 실행한다.

기존 실행은 `.\run.cmd RUN_ID --themes-only`로 DB 조회와 유료 호출 없이 검증한다. `--live`를 추가하면 테마 매칭만 유료로 실행한다. 결과는 `PIPELINE33/RUN_ID/themes/<새 ID>/`에 저장한다. [직접 연결 안내](../integration/README.md)에 입력 검증과 미분류 처리 기준을 정리했다. 아래 30개사 전용 명령과 산출물은 별도로 유지한다.

## DART 30개사 오프라인 검토

저장소 루트에서 사용하지 않은 실행 ID를 지정한다. 아래 세 명령은 각각 표본 준비, 로컬 서버 실행, 단독 HTML 내보내기다.

```powershell
.\run.cmd NEW_RUN_ID --etf --sample30
.\experiments\segments\.venv\Scripts\python.exe -X utf8 evaluation/review30.py NEW_RUN_ID
.\experiments\segments\.venv\Scripts\python.exe -X utf8 evaluation/review30.py NEW_RUN_ID --export
```

2026년 9월 누적 ETF 대상 중 기존 DART 경로가 stage1 또는 stage2인 기업을 사용한다. CJ, 삼성전자, SK하이닉스를 고정하고 나머지 종목코드 정렬 후 Python 3.12의 `random.Random(42).sample`로 27개사를 뽑는다. 고정 종목이 빠지거나 중복되면 중단한다. 재시도와 모델 호출은 0회다. 후보가 부족하거나 3·4절이 없어도 기업을 교체하지 않는다.

`PIPELINE33/NEW_RUN_ID`의 cohort, packets, preflight는 파일명에 SHA-256을 기록한다. 전사매출은 공시에서 읽은 금액·통화·범위·근거 위치를 고정 DART 감사표와 대조한다. stage2만 조정 포함 사업부 합계와 전사매출의 차이를 원본 셀별 표시 단위 절반의 합까지 허용한다. stage1은 모델의 표 선택 전까지 검산 대기다.

[로컬 검토 화면](http://127.0.0.1:8788/) 또는 `outputs/NEW_RUN_ID/review.html`에서 DART 원문을 별도로 연다. 검토 기록은 브라우저 주소와 결과 해시별로 분리된다. JSON으로 내려받아 별도로 보관하고 추출 입력으로 사용하지 않는다.

## 고정한 30개사 실행

첫 명령은 새 실행 ID에서 OpenAI 유료 추출과 조건부 3차 통합을 실행한다. 두 번째는 테마 입력 확인이며 맨 뒤에 `--live`를 붙이면 별도 유료 호출이다. 마지막 명령은 테마까지 고정한 뒤 [결과 화면](http://127.0.0.1:8789/)을 연다. `--export`를 붙이면 서버 대신 단독 HTML을 만든다.

```powershell
.\run.cmd LIVE_ID --from30=NEW_RUN_ID --live --stage3
.\experiments\segments\.venv\Scripts\python.exe -X utf8 revenue_extraction/theme30.py LIVE_ID
.\experiments\segments\.venv\Scripts\python.exe -X utf8 revenue_extraction/theme30.py LIVE_ID --products
.\experiments\segments\.venv\Scripts\python.exe -X utf8 revenue_extraction/freeze_themes.py LIVE_ID
.\experiments\segments\.venv\Scripts\python.exe -X utf8 evaluation/review30.py LIVE_ID --results
```

두 `theme30.py` 명령은 각각 입력 확인용이다. 실제 실행 시 두 줄 모두 `--live`를 추가한다. 사업부와 제품 결과를 모두 만든 뒤 `freeze_themes.py`로 최종 매핑을 고정한다. 기존 결과에 제품만 추가할 때는 사업부 호출을 반복하지 않는다.

평가 서버는 고정 이후에만 로컬 `experiments/segments/results/epic_etf_20261214.sqlite`를 읽는다. FS-Q에서 3·6·9월 세 분기의 원화 값이 모두 있는 행만 합산한다. 비교 자료를 포함한 HTML은 로컬 평가 전용이며 배포하거나 추출 입력으로 쓰지 않는다.

표본과 공시 근거를 다시 확인하고 새 폴더에만 쓴다. 요청마다 고유 식별자를 앞에 넣고 저장 응답을 재사용하지 않는다. 공급자의 캐시 쓰기는 발생할 수 있다. 1차·2차·테마 응답 ID 중복을 검사하며 3차는 코드로 처리한다. 할인 제외 추정액은 저장소의 100만 토큰당 입력 $0.10, 출력 $0.50 가정이다.

[목차](README.md) · [추출 상세](extraction.md) · [결과 해석](results.md)

## 실행 전 확인

프로젝트 루트에서 [run.cmd](../run.cmd)를 호출하면 `revenue_extraction/`로 이동해 `experiments/segments/.venv/Scripts/python.exe`로 [실행기](../revenue_extraction/run_pipeline33.py)를 시작한다. Python 3.12와 [의존성 목록](../revenue_extraction/requirements.txt)을 기준으로 한다.

- `data/dart_xml_20261212/`의 `ETF_202609.csv`, `xml_index.csv`, `main/<종목코드>/<접수번호>.xml`을 준비한다.
- ETF 분기에는 `experiments/segments/results/etf765_tags_202609/all_market_audit_202609/all_2662.csv`도 필요하다. [원본 점검 코드](../revenue_extraction/positive_krw_batch.py)의 고정 해시와 다르면 중단한다.
- 원본·과거 실행 데이터와 가상환경은 Git만으로 복원되지 않는다. API 키는 유료 실행 시에만 로컬 환경에 설정한다.

## 실행별 API 키 선택

루트 `.env`의 기본 키는 `OPENAI_API_KEY`다. 실행 명령에 `--key2`를 추가하면 1차와 2차 모두 `OPENAI_API_KEY2`를 사용한다. 두 번째 키 이름은 `OPENAI_API_KEY2`, `OPENAI_API_KEY_2`, `API_KEY2`, `API-KEY2` 순으로 찾는다. 두 번째 키가 없으면 중단한다. 키 값은 명령행이나 결과 파일에 기록하지 않는다.

```powershell
.\run.cmd sample_second_key --fresh33 --live --stage3 --key2
```

위 예시는 유료 33개사 실행이므로 새 실행 ID를 사용한다. 같은 프로젝트의 키를 바꿔도 프로젝트 지출 한도가 그대로 적용될 수 있다.

## ② 세부 매출 추출의 기본 B 구조

표 선택은 `detail`, 미확정 행의 귀속 확인은 `detail_affiliation`으로 기록한다. 귀속 판단 LLM이 `get_business_sections_34`를 요청하면 3·4절을 함께 받아 `detail_after_mcp`에서 확인한다.

메인 실행은 별도 옵션 없이 B 구조를 사용한다. 새 실행은 `cohort.detail_input=auto`와 `config.detail_mcp.mode=auto`를 기록한다. 기존 실행에 `detail_input`이 없으면 같은 기본값으로 읽고 기존 설정 파일은 보존한다.

`calls[].mcp_tools`는 요청한 도구, `calls[].evidence_chars`는 전달한 본문 길이다. [비교 실험](results.md#full7)의 실행 설정 `detail_input=full134`는 ②의 모든 사업부별 표 선택과 귀속 판단에 1·3·4절 전문을 넣는다. 이때 MCP 서버와 모델 도구는 사용하지 않는다.

**귀속 결과 추적** — ② 고정 결과의 `results[].details[].attempts[]`에서 각 시도의 `selected`, `error`, `affiliation`을 확인한다. 원문 복원 전에 실패하면 `affiliation`이 없을 수 있다.

| 귀속 기록 | 의미 |
|---|---|
| `explicit` | Python이 명칭이나 제목과 검산 조건으로 확정한 금액 셀 |
| `excluded` | 다른 사업부가 명시되어 제외한 셀 |
| `review` | 명시적 귀속 및 제외 처리 후 남은 셀 |
| `decision.keep` · `decision.reason` | 미확정 셀 중 남긴 좌표와 판단 근거 |

시도별 기록과 최종 채택 결과는 다를 수 있다. ②의 `children`과 최종 구성 결과를 함께 확인한다. 비용 집계는 [로컬 응답 재사용과 API 캐시](results.md#split14)를 구분한다.

## ETF 실행 순서

[전체 흐름도](pipeline_full.md#overview)에서 추출 에이전트 두 개와 최종 통합의 관계를 확인한다. [에이전트별 상세 흐름도](pipeline_full.md#flow)와 [중단영업 금액 검산](pipeline_full.md#stop)에서 각 분기를 확인할 수 있다. 아래 1·2·3차는 실행 코드의 단계다. 2차 안에서 원표 검산을 끝낸 뒤 세부 사업 추출로 넘어간다.

```text
공시 목록과 전사매출 점검 파일 대조
  ├─ finance       → 금융 사업부 수익 검산 → 사업부 또는 단일 항목을 공통 V3에 직접 전달
  ├─ unavailable   → 대상 제외 및 사유 확인
  ├─ stage1        → 1차 후보 탐색·선택·적합성 확인 ┐
  └─ stage2        → 검산한 사업부 원표와 금액 유지 ┴→ 2차 분류·검산
                                                     └→ --stage3 지정 시 Python 최종 통합
```

| 루트에서 실행하는 명령 | 동작 |
|---|---|
| `.\run.cmd --help` | 사용법 표시 |
| `.\run.cmd regression22_new --discontinued22` | 새 ID로 2026년 9월 중단영업 22개사 회귀 실험만 실행한다. 모델·네트워크 호출 없이 진행하며 다른 옵션과 결합하지 않는다. |
| `.\run.cmd etf_queue_01 --etf` | 모델 호출 없이 대상과 입력을 저장하고 경로별 수를 출력한 뒤 종료 |
| `.\run.cmd cj_flow_v1` | 기존 reviewed 결과와 저장 응답을 사용해 2차 재생 시도. 기존 설정 및 응답이 필요 |
| `.\run.cmd etf_live_01 --etf --live --stage3` | **유료**. 대상 전체의 1·2차 실행과 Python 최종 통합. [기타 합산 30% 재탐색](validation.md#기타와-미분류-잔액) 포함. 과거 배치의 금액 한도는 자동 적용되지 않음 |

`--etf` 없이 `--live`를 사용하면 33개사 경로를 탄다. `--fresh33`은 새 ID를 쓰는 33개사 실험용이며 `--etf`와 함께 쓸 수 없다. `--stage3`만 더해도 오프라인 ETF 준비 단계는 그대로 종료된다.

## 중단영업 회귀 실험

새 일반 배치에는 [v4 중단영업 검산](validation.md#기본-배치의-중단영업-검산)이 기본 적용된다. 새 실행 ID를 사용한다. 아래 `--discontinued22`는 원표 포함 근거를 별도로 요구하는 기존 실험을 재현한다.

실험 결과는 `results/etf765_tags_202609/discontinued/<RUN_ID>/`에 저장한다. 설정·공시 해시·셀·결정은 `frozen-*.json`, 요약은 `summary-*.csv`다. 보류가 있으면 저장 후 오류로 종료한다. 기존 ID를 재사용하지 않는다.

[보관 브랜치](https://github.com/shhan0101/final_project_dart/tree/codex/archive-before-cleanup)의 `experiments/segments`에서 `.\legacy.cmd audit_discontinued22.py RUN_ID`로 고정본의 원문 금액과 반례를 확인한다. 검산 파일은 저장소의 `outputs/<RUN_ID>/`에 기록한다. 이 옵션은 일반 실시간 배치의 기본 경로에 영향을 주지 않는다.

## 결과를 찾는 순서

[공통 경로](../revenue_extraction/pipeline_paths.py)의 `PIPELINE33/<RUN_ID>/`에서 접두어로 찾는다. 실행 ID는 영문자·숫자·밑줄·하이픈으로 구성한다.

1. `cohort-*.json`에서 대상과 설정을 확인한다. ETF의 금융 분기 결과는 `finance-*.json`, 처리 제외 종목 코드는 cohort의 `unavailable`에 있다.
2. `packets-*.json`은 회사별 입력, `reviewed-*.json`은 1차 선택 또는 직행 인계다. 준비만 한 실행에는 reviewed가 없을 수 있다.
3. `config-*.json`과 같은 이름의 폴더에서 종목코드별 2차 결과를 찾는다. 설정과 코드 해시가 달라지면 다른 폴더가 생길 수 있다.
4. 3차 결과는 `composition/<종목코드>/`, 오류·검토 기록은 `recovery3/<종목코드>/`에서 찾는다. 3차 대상이 아닌 회사는 2차 결과를 확인한다.

실행이 끝나면 입력 근거와 설정, 결과 해시를 보존하고 평가 산출물은 별도로 저장한다. 재실행 전에 [한계와 개선사항](limitations.md)을 확인한다.
