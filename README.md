# DART 사업부 매출 추출

2026년 9월 누적 공시에서 전사매출과 사업부 매출을 검산하고, 제품·서비스 구성을 ETF 테마 분석용 비중으로 정리한다. **신규 ETF 대상 분기에는 765개사, 과거 세 차례의 배치에는 708개사**가 포함됐다. [실행 결과와 비용](docs/results.md)에서 분모별 차이를 확인할 수 있다.

[문서 목차](docs/README.md) · [실행 흐름](docs/pipeline.md) · [검산 기준](docs/validation.md) · [한계와 개선사항](docs/limitations.md)

## 시작하기

Windows에서 프로젝트 루트의 PowerShell을 사용한다. [run.cmd](run.cmd)가 작업 폴더를 바꾸고 [run_pipeline33.py](experiments/segments/run_pipeline33.py)를 실행한다. 파일명의 33은 초기 실험 규모다. ETF 경로는 별도 옵션으로 선택한다.

```powershell
.\run.cmd --help
.\run.cmd etf_queue_01 --etf
```

두 번째 명령은 새 실행 ID에 **ETF 입력과 분기 목록만 준비**한다. 유료 호출은 없으며 로컬 결과 파일이 생성된다. 이미 사용한 ID와 설정이 다르면 새 ID를 쓴다. Python 가상환경과 공시 원본, 고정된 전사매출 점검 파일이 필요하다. [입력과 실행 모드](docs/pipeline.md)를 먼저 확인한다.

| 찾는 항목 | 위치 |
|---|---|
| 본 코드와 테스트 | [experiments/segments/](experiments/segments/) |
| 공통 경로 | [pipeline_paths.py](experiments/segments/pipeline_paths.py) |
| 실행별 산출물 | `experiments/segments/results/all_table_candidates/pipeline33/<RUN_ID>/` |
| 33개사 고정본 CSV 내보내기 | [export_detail33.py](experiments/segments/export_detail33.py) |
| 평가 전용 비교 | [review_pipeline33.py](experiments/segments/review_pipeline33.py) |
| DB 협업 | [Supabase 안내](docs/database/supabase_team/README.md) |

한경 자료는 [저장소 지침](AGENTS.md)에 따라 결과 고정 후 별도 평가에서만 사용한다. 기본 실행에는 평가, CSV 내보내기, DB 업로드가 포함되지 않는다.

[평가 자료 수집 도구](tools/evaluation/) · [이전 화면 실행 도구](tools/viewer/) · [과거 실험 안내](experiments/segments/README.md)
