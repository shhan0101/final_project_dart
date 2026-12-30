# ETF 구성종목 수집

국내 테마 ETF가 어떤 회사를 몇 % 담았는지 KRX에서 받아 팀 DB에 날짜별로 저장합니다. 순도 식 `Σ(편입 비중 × 테마 매출 비중) ÷ 주식 편입 비중`에서 **편입 비중**을 채우는 부분입니다.

## 흐름

평일 17:00에 Vercel이 자동으로 실행합니다. 무료 요금제의 실행 한도(300초)에 맞춰 두 번에 나눕니다.

| 회차 | 하는 일 |
|---|---|
| 1회차 | 사전 점검 → 국내 주식 ETF를 이름으로 분류 → 테마 ETF 앞쪽 절반의 구성종목 받기 |
| 2회차 | 뒤쪽 절반 받기 → ETF마다 비중 합 검산(99.5~100.5%) → DB 저장 → 전 종목 시세 저장 → 성공 기록 |

- KRX 요청 사이에 1.5초씩 쉽니다. 빈 결과가 연속 2번이면 차단으로 보고 멈춥니다.
- 멈추면 받은 구성종목을 저장하지 않고 단계와 이유만 남깁니다. 자동으로 다시 실행하지 않습니다.
- 시세만 실패하면 구성종목은 저장하고 이유를 기록합니다.
- 코스피 종목 목록이 비어 있으면 휴장일로 기록합니다.

## DB 표 (`public`)

| 표 | 내용 | 저장 방식 |
|---|---|---|
| `etf_holding` | ETF별 구성종목과 비중 | 날짜별로 쌓음 |
| `theme_etf` | 그날의 테마 ETF 목록과 주식 비중 합 | 날짜별로 쌓음 |
| `stock_daily` | 코스피·코스닥 전 종목 종가, 시가총액, 거래량 | 날짜별로 쌓음 |
| `etf_classification` | 국내 주식 ETF 전체의 분류 | 최신본만 |
| `etf_collect_log` | 하루 한 줄의 수집 결과(성공, 실패, 휴장일) | 날짜별로 쌓음 |

우선주는 `company_code`에 본주 코드를 적습니다. 현금과 선물은 `etf_holding`에 넣지 않고 `theme_etf`의 `주식외비중%`에 합쳐 둡니다.

## 파일

| 파일 | 역할 |
|---|---|
| `scripts/krx_etf.py` | KRX 요청, ETF 고르기, 구성종목 나누기, 검산 |
| `scripts/theme_words.py` | ETF 이름의 단어로 분류와 테마 정하기 |
| `scripts/save_db.py` | 표 만들기와 DB 저장 |
| `queues/collect.py` | 1·2회차 실행, 실패한 날 다시 받기 |
| `scripts/deploy_vercel.py` | Vercel 배포 |
| `vercel.json`, `pyproject.toml`, `.vercelignore` | 예약 시각, 설치할 패키지, 배포에 넣을 파일 |
| `app.py` | Vercel 배포에 필요한 웹 시작 파일(모든 요청에 404) |

새 테마나 단어는 `theme_words.py`의 `THEMES`에 더합니다.

## 실행

`etf_holdings` 폴더에서 실행합니다. Python 3.12 이상과 uv가 필요합니다.

```powershell
Set-Location etf_holdings
uv venv --python 3.12
uv pip install -r pyproject.toml
```

테스트는 KRX와 DB에 접속하지 않습니다.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts\test_krx_etf.py
```

아래 명령은 팀 DB나 운영 서버를 바꿉니다. `.env.example`을 `.env`로 복사하고 `SUPABASE_DB_URL`에 쓰기 권한이 있는 주소를 넣은 뒤 실행합니다. 웹이 쓰는 저장소 루트의 `.env`와는 따로 둡니다.

```powershell
# 실패한 날을 다시 받아 팀 DB에 저장하기(약 5분)
.\.venv\Scripts\python.exe -X utf8 queues\collect.py 2026-12-29

# 배포하기(Vercel CLI 로그인 필요, 평일 17:00 예약이 바로 켜짐)
.\.venv\Scripts\python.exe -X utf8 scripts\deploy_vercel.py
```

이미 성공한 날과 휴장일은 다시 받지 않습니다. 그래도 다시 받으려면 `etf_collect_log`에서 그날 줄을 먼저 지웁니다.

KRX에서 받은 자료와 접속 주소는 저장소에 올리지 않습니다.
