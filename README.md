# ThemeLens · DART 공시로 분석하는 ETF 테마 순도

**ETF에 편입된 기업은 해당 테마에서 실제로 얼마나 매출을 올릴까?**

ThemeLens는 국내 상장기업의 DART 공시에서 사업부와 제품별 매출을 추출하고, ETF 편입 비중을 반영해 테마별 매출 노출도를 계산합니다.

![ThemeLens 반도체 ETF 순도 상위 8개 상품의 직접 연관 매출과 미확인 비중 비교](docs/images/themelens-home.png)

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
| 공시에서 매출 추출 | 로컬 DART XML, 색인, 대상 목록, 점검 파일 | [추출 환경 설정](docs/setup.md#추출-환경-설정) |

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

[DB 권한 및 연결 문제 해결](docs/setup.md#웹-실행) · [웹 API](web/backend/README.md) · [화면 구성](web/frontend/README.md)

## 매출 추출 과정

Python이 처리 순서와 금액 검산을 관리하고, 언어 모델이 공시 표와 항목의 의미를 해석합니다.

| 단계 | 처리 내용 |
|---|---|
| 공시 준비 | XML에서 보고 기간, 통화, 연결·별도 기준과 전사매출을 확인합니다. |
| 1차 표 선택 | XBRL로 사업부 매출이 확인되면 2차로 바로 넘어갑니다. 그 외에는 공시 본문에서 후보 표를 찾고 적합성을 검토합니다. |
| 2차 매출 추출 | 매출 셀을 선택해 금액을 원문에서 읽고 사업부 합계를 검산합니다. 제품·서비스 매출이 어느 사업부에 속하는지도 확인합니다. |
| 3차 통합 | 세부 항목의 중복과 조정액을 점검하고 최종 비중을 계산합니다. 세부 근거가 부족하면 검산된 상위 사업부를 유지합니다. |
| 테마 매칭 | 고정된 매출 구성과 공시 근거를 바탕으로 31개 테마 중 해당 항목의 테마를 분류합니다. |

[입력 파일과 추출 패키지](docs/setup.md#추출-환경-설정)를 준비한 뒤 저장소 루트에서 실행합니다. 실행마다 새 ID를 사용하세요.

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
| 설치와 데이터 준비 | [전체 설정 가이드](docs/setup.md) · [ZIP 전처리](revenue_extraction/preprocessing/) · [공통 경로](revenue_extraction/pipeline_paths.py) |
| 실행과 검증 | [실행 모드와 테스트](docs/pipeline.md) · [추출 로직](docs/extraction.md) · [검산 기준](docs/validation.md) |
| 설계와 한계 | [파이프라인 선정 근거](docs/pipeline_decision.md) · [한계 및 개선사항](docs/limitations.md) |
| 테마 매칭 | [V3 연동](integration/README.md) · [이전 V2](theme_match_v2/README.md) |
| 관련 자료 | [문서 목차](docs/README.md) · [멀티에이전트 실험](experiments/multi_agent/README.md) · [이전 실험 보관 브랜치](https://github.com/shhan0101/final_project_dart/tree/codex/archive-before-cleanup) |
