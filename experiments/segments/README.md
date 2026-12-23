# 평가 자료 수집 및 이전 실험 안내

현재 추출 경로는 [루트 README](../../README.md)를 참고한다.

이전 실험이 이동한 추출 모듈을 가져올 때는 이 폴더에서 `.\legacy.cmd 스크립트명.py`로 실행한다. 예를 들어 `.\legacy.cmd audit_discontinued22.py RUN_ID`를 사용한다. 기존 가상환경과 결과는 이 폴더에 유지한다.

## 에픽파이낸스 재무표 다운로드

코스닥 전체는 tools/evaluation/ 폴더의 `epic_kosdaq.cmd`를 실행한다. KIND 코스닥 상장법인 목록은 `results/kosdaq_members.csv`, 엑셀은 `results/epic_excel_kosdaq`에 저장한다. 재실행하면 해당 폴더에 없는 기업만 받는다. `epic_kosdaq.cmd --plan`은 대상만 표시한다. 코스피와 코스닥 다운로드는 순서대로 실행한다.

코스피 전체는 tools/evaluation/ 폴더의 `epic_kospi.cmd`를 실행한다. 매번 한국거래소 KIND의 유가증권시장 상장법인을 조회해 `results/kospi_members.csv`에 기록하고, 기존과 같은 `results/epic_excel`에서 종목코드별 엑셀이 없는 기업만 받는다. `epic_kospi.cmd --plan`으로 남은 기업을 확인할 수 있다.

아래 로그인과 첫 파일 확인 절차는 두 실행 파일에 공통이다. 전체 시장 모드에서는 해당 종목 주소에서 시간 초과가 발생하면 그 종목은 보류하고 3개사 연속 시간 초과 시 중지한다. 재실행하면 보류한 기업도 다시 대상에 포함된다. 두 실행 파일은 동시에 실행하지 않는다.

tools/evaluation/ 폴더의 `epic_excel.cmd`를 더블클릭하면 코스피200 전체 중 미저장 종목을 대상으로 시작한다. PowerShell에서 `.\tools\evaluation\epic_excel.cmd --plan`으로 목록만 확인하거나 `.\tools\evaluation\epic_excel.cmd --codes 005930`으로 삼성전자만 선택할 수 있다. Edge가 필요하며 새 환경에서는 experiments/segments에서 `uv pip install --python .venv/Scripts/python.exe -r requirements-epic.txt`로 설치한다. Chrome은 `--browser chrome`으로 선택한다.

1. 새 브라우저에서 직접 로그인하고 터미널에서 Enter를 누른다. 첫 종목의 FS Core 탭을 찾거나 대시보드에서 자동 이동을 시도한다. 실패하면 실행된 브라우저에서 안내된 기업의 FS Core → Table을 직접 열고 Enter로 재시도한다. 종목 확인 후 2분 안에 Table의 엑셀 버튼을 직접 클릭한다. 세션은 실행을 마치면 닫힌다.
2. `experiments/segments/results/epic_excel/종목코드.xlsx`의 기업명, 기간, 사업부 매출 행을 확인한다. 파일 자동 검사는 재무 항목 유무와 동일 파일 중복만 확인한다.
3. 계정의 자동 다운로드 허용 범위 안에서 `.\tools\evaluation\epic_excel.cmd --codes 005930 000660 051910`으로 소량 시험한다. 매번 이미 저장된 종목을 건너뛰고 첫 미저장 종목은 직접 내려받는다. YES 입력 후 나머지는 같은 페이지 경로와 버튼 구조일 때만 자동으로 시도한다. 종목마다 기본 표시 기간이나 단위가 다를 수 있다. 필터 조작이나 추가 확인 창은 자동 재생하지 않는다.
4. 전체 대상은 `.\tools\evaluation\epic_excel.cmd --all`이며 kospi200/members.csv 기준이다. 새 기간을 받으려면 기존 결과 폴더를 먼저 다른 이름으로 보관한다. 로그인, 버튼 변경, 제한 또는 다운로드 오류가 발생하면 중지한다. 실제 사이트 호환성은 첫 시험으로 확인한다.

## 2026년 3분기 누적 50개사

- [전체 표](kospi200/answer50/manual50/index.html) · [사업부 176개](kospi200/answer50/manual50/segments.csv) · [공동 평가 134개](kospi200/answer50/manual50/scoring.csv) · [검토 대상 42개](kospi200/answer50/manual50/review_queue.csv)
- [판정 기준](kospi200/answer50/manual50/README.md)과 [금액 기준](kospi200/answer50/README.md)을 함께 확인한다. 평가에는 manual50 아래의 가정답을 쓴다. 상위 answer50의 scoring.csv는 금액 전용이다.
- [기존 Luna 실험](results/2026Q3/luna50/expanded_context/comparison.html)은 10개사 비교다. compare50.py는 products_live에 50개사 실행 결과가 모두 있어야 사용할 수 있다.

## 로컬 검증

사업부별 내부·외부매출과 비중을 보려면 [segment_weights.csv](results/2026Q3/weights50_q3/segment_weights.csv)를 연다. [공개 파서 비교 및 재현 방법](research/q3_rules/README.md)도 참고한다. experiments/segments에서 아래 명령으로 별도 SQLite와 CSV를 재생성한다. 50개사 규칙 추출만 실행하며 모델을 호출하지 않는다. 기존 가정답 및 Luna 결과는 유지된다.

```powershell
& .\.venv\Scripts\python.exe -X utf8 kospi200/weights50.py
```

기준은 [설계 문서](../../docs/archive/old_design/design.md)의 사업부 매출과 비중 절에 있다. 일반 수집의 유료 모드에서는 검산이 끝난 조정 전 금액이나 기준 미확인 금액이 있어도 외부매출 후보 표가 남아 있으면 Agent 1에 추가로 한 번 요청할 수 있다.

프로젝트 루트에서 PowerShell로 실행한다. 두 번째 명령은 XML과 수작업 판정 파일 review.txt를 읽어 manual50의 표와 평가 파일을 다시 쓴다. 두 명령 모두 외부 모델을 호출하지 않는다.

```powershell
Set-Location experiments/segments
& .\.venv\Scripts\python.exe -X utf8 kospi200/answer50/manual50/build_reference.py
& .\.venv\Scripts\python.exe -X utf8 -m pytest -q --ignore=research
```

## 실행 코드와 데이터

- 추출은 kospi200/extract.py, collect.py, audit30.py, run.py와 dartlab_rules.py가 담당한다. 저장소 루트의 data/legacy_input/ XML, data/xbrl/notes.zip, results/2026Q3/reports.csv가 필요하다.
- [FastAPI, LangGraph, LangChain, MCP 실행 안내](kospi200/HYBRID.md). 기본 조회 DB는 results/2026Q3/luna50/stopped/segments.sqlite다. 유료 분류는 별도로 실행한다.
- [DartLab 출처](research/dartlab/README.md) · [LICENSE](research/dartlab/LICENSE) · [NOTICE](research/dartlab/NOTICE)
- [이전 실험 보관본](results/legacy_28_30.zip)에 초기 28·30개사 결과, PDF 도구와 자료, TSV 발췌본, 예전 README를 보관했다. 복원할 때 별도 폴더에 압축을 풀고 필요한 파일만 가져온다.
