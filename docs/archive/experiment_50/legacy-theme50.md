# DART 사업부 매출과 ETF 테마 분석

2026년 3분기 누적 공시에서 사업부 매출을 추출하고 30개 테마로 분류하는 실험입니다. 한경 에픽파이낸스 데이터는 추출 후 비교 단계에 사용합니다.

## 이전 50개사 실험

작업 디렉터리는 `experiments/segments`입니다. CJ와 NAVER를 포함한 기존 20개사에 무작위 30개사를 추가했습니다. `samples/`에는 종목코드와 난수 시드만 저장했습니다. 원본 공시, 한경 엑셀, API 응답과 완성된 보고서는 저장소에서 제외했습니다.

| 파일 | 역할 |
| --- | --- |
| `pair_tree.py`, `pair_deep.py` | CJ·NAVER 계층별 매출 검산과 혼합 항목 재탐색 |
| `random20.py`, `run_added30.py` | LangGraph 분기, 테마 분류 및 Pydantic 검증 |
| `refine30.py`, `mkif50.py` | 일부 기업의 품목 표 재분류와 펀드 IR 예외 처리 |
| `collect50.py` | 기존 20개사와 신규 30개사 결과 결합 |
| `compare50.py` | 한경 FS-Q 분기 합계와 공시 합계 비교 |
| `render50.py`, `compare50.html` | 테마별 선정 이유와 사업부 비교 화면 생성 |
| `test50.py` | 저장된 실험 결과와 Chrome 화면 검증 |

## 실행 환경

Windows PowerShell에서 아래와 같이 준비합니다.

```powershell
Set-Location experiments/segments
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt -r requirements-epic.txt
```

라이브 분류는 프로젝트 루트의 로컬 `.env`에서 `OPENAI_API_KEY`와 `THEME_MODEL`을 읽습니다. 모델 설정은 `ratio50.py`에서 확인할 수 있습니다. 일부 과거 실험은 다른 환경변수와 데이터가 필요합니다. `--live` 실행은 API 비용이 발생할 수 있습니다.

## 데이터 의존성

이 저장소는 실험 코드 스냅샷입니다. 새로 복제한 상태에서는 실제 50개사 결과를 바로 재현할 수 없습니다. 기존 작업 환경에서 다음 자료가 필요합니다.

- 프로젝트 루트의 `data/dart_xml_20261212/main/`에 보관한 공시 XML
- `results/etf_q3_gate/kospi_q3_52s2igp9/`의 모집단, 공시 추출 결과, 비교용 fsq.json
- `results/Q3_sales_tables/basis_rows.csv`, `results/dependency_q3/edges.csv`, 한경 원본 엑셀
- `results/theme_pair_q3/`, `results/theme_random20/`, `results/theme_random50/`의 단계별 중간 산출물과 캐시

표본을 복원할 때는 `samples/theme_random20.json`과 `samples/theme_random50.json`을 각각 해당 결과 디렉터리의 `sample.json`으로 복사합니다. 기존 50개사 데이터가 준비된 환경에서는 다음 순서로 화면을 다시 생성합니다.

```powershell
.venv/Scripts/python.exe -X utf8 collect50.py
.venv/Scripts/python.exe -X utf8 compare50.py
.venv/Scripts/python.exe -X utf8 render50.py
.venv/Scripts/python.exe -X utf8 test50.py
```

화면은 `results/theme_random50/report.html`에 생성됩니다. PASS는 조정 후 합계의 절대 차이가 한경 합계의 1% 미만이라는 뜻입니다. 테마 선정의 정확도는 별도로 검토해야 합니다. 세부 매출 분리 근거가 부족한 행은 강제 기타로 표시합니다.
