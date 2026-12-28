# 사업부 테마 매칭

상장사의 사업부가 무엇을 팔아 매출을 내는지 DART 보고서에서 찾아 31개 중 메인 테마 하나를 붙입니다. 경계가 애매하고 추가 근거가 있을 때만 서브테마를 최대 2개 기록합니다. AI는 근거 문장의 번호를 답하고, 원문은 코드가 넣습니다.

실행 결과 CSV의 `theme_name`은 메인입니다. `sub_theme_1`, `sub_theme_2`와 근거 JSON `sub_evidence`는 매핑 보관용입니다. 기타, 중복, 범위 밖 문장 번호와 빈 사유는 보조 후보에서 제외합니다. `db_rows.py`는 기존 메인 열만 내보내므로 서브테마를 보존하려면 실행 결과 CSV를 유지합니다.

## 흐름

1. 보고서에서 사업의 개요, 주요 제품 및 서비스, 매출 및 수주상황 절을 잘라 냅니다.
2. 회사 매출의 1% 미만인 사업부는 AI 없이 "기타"로, 매출 추출에서 나누지 못한 "전사 미분류"와 "미분류 잔여"는 `unknown`으로 둡니다.
3. 보고서 문장마다 번호를 붙이고 회사마다 AI를 한 번 불러, 사업부마다 테마 하나와 근거 문장 번호, 이유를 받습니다.
4. 코드가 테마 이름과 문장 번호를 검사하고, 번호에 맞는 원문을 근거로 넣습니다. 통과하지 못하면 `unknown`으로 남깁니다.

## 준비

Python 3.12 이상이 필요합니다.

```
pip install -r requirements.txt
```

`.env.example`에 아래 키를 채우고 이름을 `.env`로 바꿉니다. 폴더 구조는 그대로 둡니다.

| 키 | 쓰는 곳 |
|---|---|
| `DART_API_KEY` | 보고서 받기 |
| `OPENAI_API_KEY` | 테마 고르기 |
| `TEAM_DB_ADMIN_URL` | 팀 DB의 매출 비중 읽기 |

## 실행

이 폴더에서 실행합니다. [루트 설치 안내](../README.md)에 따라 전용 가상환경을 만들고 아래 명령을 실행합니다. CSV는 Git에 포함되지 않습니다. 아래 예시 경로는 직접 준비한 DART 사업부 CSV로 바꿉니다. OpenAI 비용은 3번에서만 듭니다.

```
# PowerShell에서 가상환경 활성화
.\.venv\Scripts\Activate.ps1

# 1. 보고서 받기
python scripts/theme_match/fetch_reports.py 입력_예시/사업부_서진시스템.csv

# 2. AI를 부르지 않고 입력 크기만 확인
python scripts/theme_match/match_themes.py 입력_예시/사업부_서진시스템.csv --model gpt-6-luna --dry-run

# 3. 테마 붙이기
python scripts/theme_match/match_themes.py 입력_예시/사업부_서진시스템.csv --model gpt-6-luna --limit 50

# 4. 결과를 segment_themes 형식으로 합치기
python scripts/theme_match/db_rows.py <결과 폴더> <출력 CSV>

# 5. ETF 하나의 항목 목록 뽑기(3번의 입력), 결과로 순도 계산하기
python scripts/theme_match/etf_purity.py sample <ETF 코드> <기준일>
python scripts/theme_match/etf_purity.py purity <ETF 코드> <기준일> <결과 CSV>
```

- 사업부 CSV에는 `company_code`, `company_name`, `period`, `segment_id`, `segment_name` 칸이 있어야 합니다. `segment_id`는 `financial.revenue_weights`의 `id`입니다.
- `--limit`은 처리할 사업부 수이고, 적지 않으면 5개만 처리합니다.
- 한 번 실행의 한도는 호출 250번, $1입니다. 넘으면 멈추고, 남은 사업부는 `unknown`으로 적습니다.

## 결과

| 칸 | 내용 |
|---|---|
| `theme_name` | 테마 31개 중 하나 |
| `relation` | `direct`(테마를 붙임) 또는 `unknown`(붙이지 못함) |
| `reason` | 고른 이유 또는 붙이지 못한 이유 |
| `evidence` | DART 접수번호, 절 이름, 근거 문장 |

## 파일

| 파일 | 하는 일 |
|---|---|
| `fetch_reports.py`, `report_parts.py` | 보고서를 받아 세 절 자르기 |
| `match_themes.py` | 테마 고르기, 근거 검사 |
| `themes31.json` | 테마 이름, 정의, 예시, 경계 |
| `db_rows.py` | 결과 CSV 합치기 |
| `etf_purity.py` | ETF 하나의 순도 계산 |
| `llm.py`, `team_db.py` | OpenAI 호출과 한도, 팀 DB 읽기 전용 접속 |

## 연결하는 곳

- 테마 이름과 예시는 받은 표 그대로이고, 정의와 경계는 2026-12-28에 임시로 정한 것입니다. `themes27.json`은 웹(`web/backend/purity.py`)이 읽고 있어 남겨 두었습니다.
- 같은 회사의 사업부 이름과 매출 비중은 `company_segments()`가 팀 DB `financial.revenue_weights`에서 읽습니다. 입력 ID와 기간, 보고서 접수번호가 일치해야 합니다. 웹의 공시 항목명 기반 추정은 이 모델 실행과 별개입니다.
