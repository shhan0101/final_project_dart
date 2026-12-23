# 매출 추출기

루트 [run.cmd](../run.cmd)가 이 디렉터리에서 [run_pipeline33.py](run_pipeline33.py)를 실행한다.
[실행 안내](../docs/pipeline.md)에 따라 새 실행 ID를 사용한다. 코드 해시가 달라진 이전 실행의 고정 파일은 그대로 둔다.

- 코드와 하위 프로세스 경로는 [pipeline_paths.py](pipeline_paths.py)의 `CODE_DIR`을 따른다.
- DART 원문과 환경 설정은 저장소 루트 기준으로 찾는다.
- [원본 ZIP 전처리](../README.md#원본-zip-전처리)는 `preprocessing/`의 두 도구로 수행한다. 이미 XML과 색인이 있으면 생략한다.
- 기존 `experiments/segments/`에는 가상환경, 로컬 회귀 입력과 실행 결과가 남아 있다.
- 루트에서 `.\revenue_extraction\test.cmd`로 오프라인 테스트를 실행한다. ETF 스캐너의 프로세스 단위 접근 제한을 유지하기 위해 MCP와 과거 선택표 테스트를 분리한다. 후자는 로컬 회귀 데이터가 필요하다.
