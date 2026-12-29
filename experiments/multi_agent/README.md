# 매출 추출 멀티에이전트 실험

**실험 보관용** · 기본 실행은 저장소 루트의 [run.cmd](../../run.cmd)다. 운영 코드에서 이 패키지를 불러오지 않는다. [33개사 비교 및 발표 자료](../../docs/pipeline_decision.md)에서 선정 근거와 결과 파일 식별자를 확인할 수 있다.

## 구성

| 파일 | 역할 |
|---|---|
| [revenue_supervisor.py](revenue_supervisor.py) | LangGraph 상태, 위임과 복귀, 후보 검산, 최종 선택 |
| [table_catalog.py](table_catalog.py) | 공시별 표 색인과 원문 조회 |
| [batch_search_supervisor.py](batch_search_supervisor.py) | 사업부 일괄 탐색과 미확보 사업부 재탐색 |
| [segment_supervisor.py](segment_supervisor.py) | 사업부 우선 탐색과 제품표 보관 |
| [parallel_supervisor.py](parallel_supervisor.py) | 사업부별 병렬 탐색 실험 |
| [bench_batch33.py](bench_batch33.py) | 33개사 입력 점검 및 실행 |
| [compare_batch33.py](compare_batch33.py), [compare_sol_rows.py](compare_sol_rows.py) | 고정 결과의 비용·계층 비교와 항목별 대조표 |
| [bench_supervisor.py](bench_supervisor.py), [bench_routed5.py](bench_routed5.py), [compare_supervisor.py](compare_supervisor.py) | 초기 반기 실험과 공통 해시 검증 |

공시 파싱, 단위 복원, 모델 호출 등 공통 코드는 [revenue_extraction](../../revenue_extraction/)에서 가져온다. 해당 폴더의 기존 모듈 경로를 실험 패키지 초기화 시에만 추가한다. 아래 명령은 모두 저장소 루트에서 실행한다.

## 오프라인 점검

```powershell
$py = ".\experiments\segments\.venv\Scripts\python.exe"
& $py -B -X utf8 -m pytest -q experiments/multi_agent
& $py -B -X utf8 -m experiments.multi_agent.bench_batch33 --luna
```

두 번째 명령은 저장된 DART 입력 묶음과 공시 33건의 해시, 기간을 확인한다. 데이터가 없는 새 환경에서는 합성 테스트만 실행할 수 있다. 모델 호출은 `--live`를 붙일 때만 발생한다. 기존 실험 결과 폴더는 덮어쓰지 않는다. 새로운 유료 실험은 별도 실행 ID와 기간, 검산 규칙을 정한 뒤 진행한다.

## 저장된 결과로 비교 웹 재생성

아래 명령은 기존 공시와 결과 파일이 로컬에 있을 때만 동작한다. 추출기와 다른 프로세스에서 실행하며 API를 호출하지 않는다. HTML과 CSV만 `outputs/period10_1225/`에 다시 쓴다.

```powershell
& $py -B -X utf8 -m experiments.multi_agent.compare_batch33
& $py -B -X utf8 -m experiments.multi_agent.compare_batch33 --sol
& $py -B -X utf8 -m experiments.multi_agent.compare_sol_rows
& $py -B -X utf8 -m experiments.multi_agent.compare_batch33 --luna
& $py -B -X utf8 -m experiments.multi_agent.compare_sol_rows --luna
```

| 실행 인자 | 저장된 실험 ID | 결과 페이지 |
|---|---|---|
| 기본 | `q3_batch_search33_02` | `q3-33-v2.html` |
| `--sol` | `q3_batch_search33_sol01` | `q3-33-sol.html`, `q3-sol-side.html` |
| `--luna` | `q3_batch_search33_luna01` | `q3-33-luna.html`, `q3-luna-side.html` |

비교 기준은 `product_combined33_01`의 고정 표시 결과다. 기본 비교에는 기간·그룹 검증 보완 전의 `q3_batch_search33_01`도 사용한다. 모든 원본 결과는 `experiments/segments/results/all_table_candidates/pipeline33/`에 그대로 있다.

## 설계와 제약

[검산과 제약](notes.md) · [초기 실험 기록](supervisor_pilot.md) · [자율 표 탐색 설계](autonomous_table_search.md) · [초기 에이전트 구상](autonomous_agent.md)
