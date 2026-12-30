# ThemeLens · DART 공시로 분석하는 ETF 테마 순도

**ETF에 편입된 기업은 해당 테마에서 실제로 얼마나 매출을 올릴까?**

ThemeLens는 국내 상장기업의 DART 공시에서 사업부와 제품별 매출을 추출하고, ETF 편입 비중을 반영해 테마별 매출 노출도를 계산합니다.

[분석 예시](#분석-예시) · [빠른 시작](#빠른-시작) · [매출 추출 과정](#매출-추출-과정) · [상세 문서](#상세-문서)

## 분석 예시

### 기업 매출을 사업부와 제품으로 나누기

[두산로보틱스 2026년 3분기 보고서](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261116001963)에는 사업부별·제품별 매출을 구분하는 XBRL 태그가 없습니다. 공시 본문의 서로 다른 두 표를 연결해 다음과 같이 1~9월 누적 매출을 정리했습니다.

| 사업부 | 사업부 매출(원) | 세부 항목 | 세부 매출(백만원) |
|---|---:|---|---:|
| 협동로봇 | 24,312,790,339 | 로봇 Arm | 18,781 |
| | | 부품 등 기타 | 5,532 |
| 자동화 솔루션 | 24,831,209,145 | EOL/CMI | 24,831 |
| **합계** | **49,143,999,484** | | **49,144** |

사업부 매출 합계와 공시 연결 매출의 **검산 차이는 0원**입니다. 세부 매출은 원표에 표시된 백만원 단위를 유지했습니다.

### 기업 매출을 ETF 순도로 환산하기

예를 들어 ETF가 A기업을 20% 편입하고 A기업 매출의 60%가 로봇 테마에 직접 연결된다면, 이 기업이 ETF 전체에서 차지하는 로봇 매출 기여도는 **20% × 60% = 12%p**입니다.

> **테마 순도** = 편입 종목별 (편입 비중 × 해당 테마 매출 비중)의 합 ÷ 주식 편입 비중의 합 × 100

화면에서는 ETF별 순도와 편입 종목의 공시 근거를 확인하고, 유사 ETF와 순도 이력을 비교할 수 있습니다. 직접 연관된 메인 테마만 계산에 사용하며, 매출 근거가 부족한 비중은 **미확인**으로 구분합니다. 순도는 테마 노출도를 나타내며 투자 수익률을 예측하지 않습니다.

## 빠른 시작

| 목적 | 필요한 것 | 안내 |
|---|---|---|
| 코드와 검산 로직 살펴보기 | 저장소 코드 | [실행 흐름](docs/pipeline_full.md) · [검산 기준](docs/validation.md) |
| 웹 서버 테스트 실행 | Python 3.12, uv | 아래 설치 및 테스트 명령 |
| 웹에서 ETF 조회 | 기존 데이터가 있는 Supabase 읽기 권한 | [웹 실행](#웹-실행) |
| 공시에서 매출 추출 | 로컬 DART XML, 색인, 대상 목록, 점검 파일 | [추출 환경 설정](#설치-상세) |

공시 원본, 실행 데이터와 DB 접속 정보는 저장소에 포함되어 있지 않습니다. **DB 계정 없이도 웹 백엔드 테스트를 실행할 수 있습니다.**

### 설치 및 테스트

Windows PowerShell 기준입니다. [Git](https://git-scm.com/downloads/win)과 [uv](https://docs.astral.sh/uv/getting-started/installation/)를 준비하세요. 이미 복제한 경우 저장소 루트에서 가상환경 설정부터 시작하세요.

```powershell
git clone https://github.com/shhan0101/final_project_dart.git
Set-Location final_project_dart
```

```powershell
$py = ".\experiments\segments\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { uv venv --python 3.12 .\experiments\segments\.venv }
uv pip install --python $py -r .\web\backend\requirements.txt
& $py -X utf8 -m unittest discover -s web/backend -t .
```

### 웹 실행

1. 저장소 루트에 `.env` 파일을 준비합니다. 기존 파일이 있으면 그대로 사용합니다.

   ```powershell
   if (-not (Test-Path .\.env)) { Copy-Item .\.env.example .\.env }
   notepad .\.env
   ```

2. `SUPABASE_DB_URL`에 읽기 전용 PostgreSQL 연결 문자열을 입력하고 저장합니다. 관련 기사 검색을 사용하려면 `NAVER_CLIENT_ID`와 `NAVER_CLIENT_SECRET`도 입력합니다. 각 설정은 한 줄씩 작성하고 실제 키는 커밋하지 마세요.
3. 아래 명령으로 프론트엔드와 백엔드를 함께 실행합니다.

   ```powershell
   .\run_web.cmd
   ```

서버가 시작되면 [로컬 ThemeLens](http://127.0.0.1:8787/)를 엽니다. 종료는 `Ctrl+C`, DB 데이터 갱신은 서버 재시작으로 할 수 있습니다. 웹 조회에는 OpenAI 키, DART 키, Node.js가 필요하지 않습니다.

[DB 권한 및 연결 문제 해결](#설치-상세) · [웹 API](web/backend/README.md) · [화면 구성](web/frontend/README.md)

## 매출 추출 과정

Python이 처리 순서와 금액 검산을 관리하고, 언어 모델이 공시 표와 항목의 의미를 해석합니다.

| 단계 | 처리 내용 |
|---|---|
| 공시 준비 | XML에서 보고 기간, 통화, 연결·별도 기준과 전사매출을 확인합니다. |
| 1차 표 선택 | XBRL로 사업부 매출이 확인되면 2차로 바로 넘어갑니다. 그 외에는 공시 본문에서 후보 표를 찾고 적합성을 검토합니다. |
| 2차 매출 추출 | 매출 셀을 선택해 금액을 원문에서 읽고 사업부 합계를 검산합니다. 제품·서비스 매출이 어느 사업부에 속하는지도 확인합니다. |
| 3차 통합 | 세부 항목의 중복과 조정액을 점검하고 최종 비중을 계산합니다. 세부 근거가 부족하면 검산된 상위 사업부를 유지합니다. |
| 테마 매칭 | 고정된 매출 구성과 공시 근거를 바탕으로 31개 테마 중 해당 항목의 테마를 분류합니다. |

[입력 파일과 추출 패키지](#설치-상세)를 준비한 뒤 저장소 루트에서 실행합니다. 실행마다 새 ID를 사용하세요.

```powershell
.\run.cmd --help

# 오프라인으로 ETF 대상과 공시 입력 준비
.\run.cmd etf_queue_01 --etf

# 유료 실행 예시. OpenAI API 키를 설정하고 필요한 경우에만 주석을 해제하세요.
# .\run.cmd etf_live_01 --etf --live --themes
```

`--themes`는 3차 통합과 테마 매칭을 포함합니다. 기본 결과는 `experiments/segments/results/all_table_candidates/pipeline33/<RUN_ID>/`에 저장되며, DB 저장은 [별도 옵션](integration/README.md)으로 실행합니다.

## 결과를 읽을 때

- **매출 구성 확보율**은 전체 대상 중 검산된 매출 구성을 얻은 기업의 비율입니다. 실행 시점과 대상에 따라 달라지므로 [배치별 결과와 비용](docs/results.md)에서 표본을 함께 확인하세요.
- **합계 검산**은 공시 표시 단위에 따른 반올림을 허용합니다. 합계가 맞아도 제품 누락이나 사업부 귀속 오류가 남을 수 있습니다.
- **평가 자료 분리**를 위해 추출 결과와 해시를 먼저 고정합니다. 한경 에픽파이낸스 자료는 이후 별도 비교 평가에만 사용합니다.

## 상세 문서

| 주제 | 문서 및 코드 |
|---|---|
| 설치와 데이터 준비 | [전체 설정 가이드](#설치-상세) · [ZIP 전처리](revenue_extraction/preprocessing/) · [공통 경로](revenue_extraction/pipeline_paths.py) |
| 실행과 검증 | [실행 모드와 테스트](docs/pipeline.md) · [추출 로직](docs/extraction.md) · [검산 기준](docs/validation.md) |
| 설계와 한계 | [파이프라인 선정 근거](docs/pipeline_decision.md) · [한계 및 개선사항](docs/limitations.md) |
| 테마 매칭 | [V3 연동](integration/README.md) · [이전 V2](theme_match_v2/README.md) |
| 관련 자료 | [문서 목차](docs/README.md) · [멀티에이전트 실험](experiments/multi_agent/README.md) · [이전 실험 보관 브랜치](https://github.com/shhan0101/final_project_dart/tree/codex/archive-before-cleanup) |

## 설치 상세

<details>
<summary>웹 DB 연결과 조회 권한 확인</summary>

- Supabase 프로젝트의 **Connect**에서 받은 사용자명, 호스트와 포트를 사용한다. 비밀번호를 직접 넣을 때 `@`, `#` 같은 예약 문자는 암호 부분만 URL 인코딩한다. 프로젝트 HTTPS 주소나 anon 키는 사용할 수 없다.
- 실제 접속 정보는 로컬 `.env`에만 저장한다. `.env.example`, Git 커밋, 공유 로그에 비밀번호를 넣지 않는다.

### 3. 서버 실행과 접속

```powershell
.\run_web.cmd
```

PowerShell에 `Uvicorn running`이 표시되면 창을 열어 둔 채 [ThemeLens 열기](http://127.0.0.1:8787/)를 누른다. 각자 서버를 실행한 PC에서 접속한다.

- **종료**하려면 PowerShell에서 `Ctrl+C`를 누른다. 다음부터는 저장소 루트에서 `.\run_web.cmd`만 실행하면 된다.
- **데이터 갱신**은 서버를 다시 시작하면 된다. 시작할 때 DB를 읽으며 빈 DB에 결과를 생성하지 않는다.
- **연결 오류**가 나면 파일명이 `.env.txt`로 저장되지 않았는지와 DB 접속 정보를 확인한다. `permission denied`가 뜨면 아래 표의 조회 권한을 관리자에게 요청한다.

| 스키마 | 웹 계정에 필요한 조회 대상 |
|---|---|
| `public` | `theme_etf`, `etf_holding`, `etf_classification`, `etf_selection_basis`, `stock_daily` |
| `financial` | `extraction_runs`, `segment_revenues`, `segment_themes`, `company_financials` |

</details>

<details>
<summary>추출 환경 설정, 공시 파일 준비 및 이전 V2 실행</summary>

## 추출 환경 설정

설치 및 테스트에서 만든 가상환경에 추출 패키지를 설치한다. 기존 `.env`가 없으면 예시 파일을 복사한다.

```powershell
if (-not (Test-Path .\.env)) { Copy-Item .\.env.example .\.env }
uv pip install --python .\experiments\segments\.venv\Scripts\python.exe -r .\revenue_extraction\requirements.txt
```

`--live` 실행에는 루트 `.env`에 [OpenAI API 키](https://platform.openai.com/api-keys)를 `OPENAI_API_KEY`로 설정한다. `--key2`를 쓸 때는 `OPENAI_API_KEY2`를 채운다. 유료 실행 전 설정된 모델 접근 권한을 확인한다.

| 작업 | 필요한 로컬 파일 | 필요한 설정 |
|---|---|---|
| ETF 웹 조회 | 웹 실행 환경 | 루트 `.env`의 `SUPABASE_DB_URL` |
| ETF 추출 준비 | 본문 XML, 색인, 대상 목록, 고정 점검 CSV | 키 없이 가능 |
| 매출 추출과 3차 통합 | 같은 입력 또는 33개사 고정 명단과 해당 XML | 루트 `.env`의 OpenAI 키 |
| 별도 테마 매칭 V2 | 사업부 CSV, 공시 절 JSON | `theme_match_v2/.env` 사용 |

### 4. 공시 XML과 점검 파일 배치

팀에서 받은 XML과 색인 CSV가 이미 아래 구조로 준비돼 있다면 전처리는 건너뛴다. 원본 ZIP만 받았다면 아래의 [원본 ZIP 전처리](#원본-zip-전처리)를 먼저 진행한다. GitHub나 Supabase에 XML을 업로드할 필요가 없다. 압축을 푼 뒤 `dart_xml_20261212` 폴더가 두 번 중첩되지 않도록 한다.

```text
저장소 루트/
├── run.cmd
├── .env
├── data/
│   └── dart_xml_20261212/
│       ├── main/
│       │   └── <종목코드 6자리>/
│       │       └── <접수번호 14자리>.xml
│       ├── xml_index.csv
│       └── ETF_202609.csv
└── experiments/segments/results/
    └── etf765_tags_202609/all_market_audit_202609/
        └── all_2662.csv
```

- 본문 예시 경로는 `data/dart_xml_20261212/main/000080/20261113000784.xml`이다. 종목코드의 앞자리 0과 알파벳을 유지한다. 첨부 문서는 `main/`에 섞지 않는다.
- `xml_index.csv`와 `ETF_202609.csv` 안의 본문 경로는 `main/<종목코드>/<접수번호>.xml` 형식이다. 2026년 9월 기준 대상은 765개사다. XML이나 CSV를 편집기로 다시 저장하면 해시가 바뀔 수 있다.
- `all_2662.csv`는 팀에서 고정한 DART 전사매출 점검 파일이다. [검증 코드](revenue_extraction/positive_krw_batch.py)의 `BASE_HASH`와 일치해야 한다. 누락되면 같은 실행본을 받아야 한다. 새로 만든 빈 CSV로 대체할 수 없다.
- `--fresh33`은 [실행 코드](revenue_extraction/batch33_start.py)에 지정된 `experiments/segments/results/all_table_candidates/pipeline33/cj_flow_v1/cohort-*.json` 고정 명단과 대상 XML이 필요하다.

```powershell
$dart = ".\data\dart_xml_20261212"
Test-Path "$dart\main"
Test-Path "$dart\xml_index.csv"
Test-Path "$dart\ETF_202609.csv"
Get-FileHash .\experiments\segments\results\etf765_tags_202609\all_market_audit_202609\all_2662.csv -Algorithm SHA256
```

#### 원본 ZIP 전처리

[전처리 도구](revenue_extraction/preprocessing/)는 `run.cmd`와 별도로 실행한다. 2026년 9월 대상의 원본 묶음에 맞춰져 있다. 기존 색인 CSV를 다시 쓰므로 처음 준비할 때만 실행하고, 기존 자료를 재처리할 때는 먼저 백업한다.

1. [check_dart_archive.py](revenue_extraction/preprocessing/check_dart_archive.py)는 하위 폴더에 `manifest_all.csv`가 있고 공시별 `종목코드_접수번호.zip`을 포함한 묶음을 읽는다. `data/dart_xml_20261212/`에 본문과 첨부를 구분해 풀고 XML 해시와 초기 색인을 기록한다.
2. [index_dart_xml.py](revenue_extraction/preprocessing/index_dart_xml.py)는 정상 접수번호 10,420건과 XML 해시를 확인하고 사업 내용 구간을 점검한다. 팀에서 받은 대상 목록 `experiments/segments/results/etf_theme_scope_2026Q3.csv`가 필요하다. 검토 폴더의 XML을 본문·첨부 폴더로 옮길 수 있으며, `xml_index.csv`를 갱신하고 `ETF_202609.csv`를 생성한다.

저장소 루트의 PowerShell에서 ZIP 경로를 실제 파일 위치로 바꿔 실행한다.

```powershell
$py = ".\experiments\segments\.venv\Scripts\python.exe"
& $py -X utf8 .\revenue_extraction\preprocessing\check_dart_archive.py "D:\DART\bundle.zip"
if ($LASTEXITCODE -ne 0) { throw "ZIP 검사 실패" }
& $py -X utf8 .\revenue_extraction\preprocessing\index_dart_xml.py
```

결과의 `missing.csv`, `review.csv`, `business_check.csv`를 확인한다. 전처리 두 단계에서 `all_2662.csv`는 생성하지 않는다.

### 5. 추출 실행

```powershell
.\run.cmd --help
# 오프라인 준비만 실행
.\run.cmd etf_queue_01 --etf
# 아래 명령은 유료 모델을 호출하므로 필요할 때만 주석을 해제한다.
# .\run.cmd etf_live_01 --etf --live --stage3
```

새 실행마다 다른 ID를 사용한다. [실행 모드와 결과 경로](docs/pipeline.md)를 참고한다. 로컬 XML을 사용하는 이 경로에는 DART API 키가 필요 없다.

### 6. 테마 매칭 V3 직접 연결

[직접 연결 안내](integration/README.md)에 따라 추출 시 `--themes`를 추가하거나 기존 실행에 `--themes-only`를 사용한다. DB 없이 검산 결과를 사용한다.

## 이전 V2를 별도로 실행할 때

루트와 별개로 `theme_match_v2/.env`를 읽는다. OpenAI 패키지 버전이 달라 전용 환경을 사용한다.

```powershell
Set-Location .\theme_match_v2
if (-not (Test-Path .\.env)) { Copy-Item .\.env.example .\.env }
if (-not (Test-Path .\.venv\Scripts\python.exe)) { uv venv --python 3.12 .\.venv }
uv pip install --python .\.venv\Scripts\python.exe -r .\requirements.txt
notepad .\.env
Set-Location ..
```

- `TEAM_DB_ADMIN_URL`에는 DART 출처 사업부를 조회할 PostgreSQL 연결 문자열을 넣는다. 같은 DB의 조회 권한이 있다면 `SUPABASE_DB_URL`에 쓴 값을 사용한다. `--dry-run`에서도 연결한다.
- `OPENAI_API_KEY`는 모델 호출용이다. `DART_API_KEY`는 별도 다운로드 스크립트 `fetch_reports.py`를 사용할 때만 [OpenDART](https://opendart.fss.or.kr/)에서 발급받아 입력한다.
- [V2 실행 안내](theme_match_v2/README.md)의 CSV와 `01_data/processed/theme_eval/report_parts/` 입력은 별도로 준비한다. 기본 연결은 V3를 사용한다.

</details>
