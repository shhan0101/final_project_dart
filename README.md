# DART 사업부 매출 추출

2026년 9월 누적 공시에서 전사매출과 사업부 매출을 검산하고, 제품·서비스 구성을 ETF 테마 분석용 비중으로 정리한다. **신규 ETF 대상 분기에는 765개사, 과거 세 차례의 배치에는 708개사**가 포함됐다. [실행 결과와 비용](docs/results.md)에서 분모별 차이를 확인할 수 있다.

[문서 목차](docs/README.md) · [실행 흐름](docs/pipeline.md) · [검산 기준](docs/validation.md) · [한계와 개선사항](docs/limitations.md)

## 운영 구조

기본 실행은 **고정 파이프라인**으로 확정했다. Python이 처리 순서와 검산을 관리하고 LLM이 표 선택과 매출 항목 해석을 담당한다. `run.cmd`에서 `revenue_extraction/run_pipeline33.py`를 실행한다.

[선정 근거와 33개사 발표 자료](docs/pipeline_decision.md) · [멀티에이전트 실험 보관소](experiments/multi_agent/README.md)

## 처음 실행하기

Windows PowerShell에서 `run.cmd`가 있는 저장소 루트를 작업 폴더로 사용한다. 아래 예시는 Python 3.12와 [uv](https://docs.astral.sh/uv/getting-started/installation/) 기준이다. **웹 화면만 확인하려면 1~3단계만 진행한다.** 원본 공시와 DB 암호는 Git에 들어 있지 않다.

| 작업 | 필요한 로컬 파일 | 필요한 설정 |
|---|---|---|
| ETF 웹 조회 | 웹 실행 환경 | 루트 `.env`의 `SUPABASE_DB_URL` |
| ETF 추출 준비 | 본문 XML, 색인, 대상 목록, 고정 점검 CSV | 키 없이 가능 |
| 매출 추출과 3차 통합 | 같은 입력 또는 33개사 고정 명단과 해당 XML | 루트 `.env`의 OpenAI 키 |
| 별도 테마 매칭 V2 | 사업부 CSV, 공시 절 JSON | `theme_match_v2/.env` 사용 |

### 1. 실행 환경 설치

```powershell
# 최초 1회만 생성한다. 기존 가상환경은 유지한다.
if (-not (Test-Path .\experiments\segments\.venv\Scripts\python.exe)) {
    uv venv --python 3.12 .\experiments\segments\.venv
}
$py = ".\experiments\segments\.venv\Scripts\python.exe"
uv pip install --python $py -r .\web\backend\requirements.txt
# 매출 추출도 실행할 때 추가 설치
uv pip install --python $py -r .\revenue_extraction\requirements.txt
```

### 2. 환경 변수 입력

```powershell
if (-not (Test-Path .\.env)) { Copy-Item .\.env.example .\.env }
notepad .\.env
```

파일 이름은 `.env`로 저장한다. `.env.txt`가 되지 않도록 확인한다. 아래 값은 형식 예시다. 필요한 줄만 실제 값으로 채우고 사용하지 않는 키는 비워 둔다.

```dotenv
SUPABASE_DB_URL=postgresql://USER:PASSWORD@HOST:PORT/postgres
OPENAI_API_KEY=
OPENAI_API_KEY2=
```

- `SUPABASE_DB_URL`에는 Supabase 프로젝트의 **Connect**에서 복사한 [PostgreSQL 연결 문자열](https://supabase.com/docs/guides/database/connecting-to-postgres)을 넣는다. 사용자명, 호스트와 포트는 복사한 값을 유지하고 암호 자리만 DB 비밀번호로 교체한다. 암호에 `@`나 `#` 같은 예약 문자가 있으면 암호 부분만 URL 인코딩한다. 프로젝트 HTTPS 주소나 anon 키는 사용할 수 없다.
- `OPENAI_API_KEY`에는 [OpenAI API 키](https://platform.openai.com/api-keys)를 넣는다. `--live` 실행에 필요하다. `--key2`를 쓸 때는 `OPENAI_API_KEY2`를 채운다. 유료 실행 전 설정된 모델 접근 권한을 확인한다.
- 실제 키는 로컬 `.env`에만 넣는다. `.env.example`, 프론트엔드 코드, 커밋이나 공유 로그에 비밀번호와 키를 넣지 않는다.

### 3. 웹사이트 실행

```powershell
.\run_web.cmd
```

[ETF 탐색기 열기](http://127.0.0.1:8787/) · 종료는 `Ctrl+C`. 시작 시 Supabase의 데이터를 읽으므로 DB 갱신 후에는 서버를 재시작한다. 웹 계정은 `public.theme_etf`, `public.etf_holding`, `public.etf_classification`, `public.etf_selection_basis`, `financial.extraction_runs`, `financial.segment_revenues`, `financial.segment_themes`를 조회할 수 있어야 한다. 빈 DB에 실행하면 데이터가 자동으로 생성되지 않는다.

ETF 태그는 DB 원본을 사용한다. 화면의 순도는 공시 매출 항목명과 사업부명으로 계산한 추정치다. 사업부 매칭기의 서브테마는 표시하거나 합산하지 않는다.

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

#### 이전 V2를 별도로 실행할 때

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

## 저장소 구성

| 찾는 항목 | 위치 |
|---|---|
| 매출 추출기와 테스트 | [revenue_extraction/](revenue_extraction/) |
| 원본 ZIP 검증과 XML 색인 | [revenue_extraction/preprocessing/](revenue_extraction/preprocessing/) |
| 로컬 가상환경과 실행 데이터 | `experiments/segments/` (Git 제외) |
| 테마 매칭 | [V3 직접 연결](integration/README.md) |
| 모듈 연결 설계 | [integration/](integration/) |
| 웹 화면과 API | [프론트엔드](web/frontend/) · [백엔드](web/backend/) |
| 공통 경로 | [pipeline_paths.py](revenue_extraction/pipeline_paths.py) |
| 실행별 산출물 | `experiments/segments/results/all_table_candidates/pipeline33/<RUN_ID>/` |
| 이전 실험과 도구 | [보관 브랜치](https://github.com/shhan0101/final_project_dart/tree/codex/archive-before-cleanup) |

한경 자료는 결과 고정 후 별도 평가에서만 사용한다. 기본 실행에는 평가, CSV 내보내기, DB 업로드가 포함되지 않는다.
