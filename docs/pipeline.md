# 파이프라인

[목차](README.md) · [추출 상세](extraction.md) · [결과 해석](results.md)

## 실행 전 확인

프로젝트 루트에서 [run.cmd](../run.cmd)를 호출하면 `revenue_extraction/`로 이동해 `experiments/segments/.venv/Scripts/python.exe`로 [실행기](../revenue_extraction/run_pipeline33.py)를 시작한다. Python 3.12와 [의존성 목록](../revenue_extraction/requirements.txt)을 기준으로 한다.

- `data/dart_xml_20261212/`의 `ETF_202609.csv`, `xml_index.csv`, `main/<종목코드>/<접수번호>.xml`을 준비한다.
- ETF 분기에는 `experiments/segments/results/etf765_tags_202609/all_market_audit_202609/all_2662.csv`도 필요하다. [원본 점검 코드](../revenue_extraction/positive_krw_batch.py)의 고정 해시와 다르면 중단한다.
- 원본·과거 실행 데이터와 가상환경은 Git만으로 복원되지 않는다. API 키는 유료 실행 시에만 로컬 환경에 설정한다.

## 실행별 API 키 선택

루트 `.env`의 기본 키는 `OPENAI_API_KEY`다. 실행 명령에 `--key2`를 추가하면 1차와 2차 모두 `OPENAI_API_KEY2`를 사용한다. 두 번째 키 이름은 `OPENAI_API_KEY2`, `OPENAI_API_KEY_2`, `API_KEY2`, `API-KEY2` 순으로 찾는다. 두 번째 키가 없으면 중단한다. 키 값은 명령행이나 결과 파일에 기록하지 않는다.

```powershell
.\run.cmd sample_second_key --fresh33 --live --stage3 --key2
```

위 예시는 유료 33개사 실행이므로 새 실행 ID를 사용한다. 같은 프로젝트의 키를 바꿔도 프로젝트 지출 한도가 그대로 적용될 수 있다.

## ② 세부 매출 추출의 기본 B 구조

표 선택은 `detail`, 미확정 행의 귀속 확인은 `detail_affiliation`으로 기록한다. 귀속 판단 LLM이 `get_business_sections_34`를 요청하면 3·4절을 함께 받아 `detail_after_mcp`에서 확인한다.

메인 실행은 별도 옵션 없이 B 구조를 사용한다. 새 실행은 `cohort.detail_input=auto`와 `config.detail_mcp.mode=auto`를 기록한다. 기존 실행에 `detail_input`이 없으면 같은 기본값으로 읽고 기존 설정 파일은 보존한다.

`calls[].mcp_tools`는 요청한 도구, `calls[].evidence_chars`는 전달한 본문 길이다. [비교 실험](results.md#full7)의 실행 설정 `detail_input=full134`는 ②의 모든 사업부별 표 선택과 귀속 판단에 1·3·4절 전문을 넣는다. 이때 MCP 서버와 모델 도구는 사용하지 않는다.

**귀속 결과 추적** — ② 고정 결과의 `results[].details[].attempts[]`에서 각 시도의 `selected`, `error`, `affiliation`을 확인한다. 원문 복원 전에 실패하면 `affiliation`이 없을 수 있다.

| 귀속 기록 | 의미 |
|---|---|
| `explicit` | Python이 명칭이나 제목과 검산 조건으로 확정한 금액 셀 |
| `excluded` | 다른 사업부가 명시되어 제외한 셀 |
| `review` | 명시적 귀속 및 제외 처리 후 남은 셀 |
| `decision.keep` · `decision.reason` | 미확정 셀 중 남긴 좌표와 판단 근거 |

시도별 기록과 최종 채택 결과는 다를 수 있다. ②의 `children`과 최종 구성 결과를 함께 확인한다. 비용 집계는 [로컬 응답 재사용과 API 캐시](results.md#split14)를 구분한다.

## ETF 실행 순서

[전체 흐름도](pipeline_full.md#overview)에서 추출 에이전트 두 개와 최종 통합의 관계를 확인한다. [에이전트별 상세 흐름도](pipeline_full.md#flow)와 [중단영업 금액 검산](pipeline_full.md#stop)에서 각 분기를 확인할 수 있다. 아래 1·2·3차는 실행 코드의 단계다. 2차 안에서 원표 검산을 끝낸 뒤 세부 사업 추출로 넘어간다.

```text
공시 목록과 전사매출 점검 파일 대조
  ├─ finance       → 금융 대표 원표와 업종 고정 비중 별도 저장
  ├─ unavailable   → 대상 제외 및 사유 확인
  ├─ stage1        → 1차 후보 탐색·선택·적합성 확인 ┐
  └─ stage2        → 검산한 사업부 원표와 금액 유지 ┴→ 2차 분류·검산
                                                     └→ --stage3 지정 시 Python 최종 통합
```

| 루트에서 실행하는 명령 | 동작 |
|---|---|
| `.\run.cmd --help` | 사용법 표시 |
| `.\run.cmd regression22_new --discontinued22` | 새 ID로 2026년 9월 중단영업 22개사 회귀 실험만 실행한다. 모델·네트워크 호출 없이 진행하며 다른 옵션과 결합하지 않는다. |
| `.\run.cmd etf_queue_01 --etf` | 모델 호출 없이 대상과 입력을 저장하고 경로별 수를 출력한 뒤 종료 |
| `.\run.cmd cj_flow_v1` | 기존 reviewed 결과와 저장 응답을 사용해 2차 재생 시도. 기존 설정 및 응답이 필요 |
| `.\run.cmd etf_live_01 --etf --live --stage3` | **유료**. 대상 전체의 1·2차 실행과 Python 최종 통합. [기타 합산 30% 재탐색](validation.md#기타와-미분류-잔액) 포함. 과거 배치의 금액 한도는 자동 적용되지 않음 |

`--etf` 없이 `--live`를 사용하면 33개사 경로를 탄다. `--fresh33`은 새 ID를 쓰는 33개사 실험용이며 `--etf`와 함께 쓸 수 없다. `--stage3`만 더해도 오프라인 ETF 준비 단계는 그대로 종료된다.

## 중단영업 회귀 실험

새 일반 배치에는 [v4 중단영업 검산](validation.md#기본-배치의-중단영업-검산)이 기본 적용된다. 새 실행 ID를 사용한다. 아래 `--discontinued22`는 원표 포함 근거를 별도로 요구하는 기존 실험을 재현한다.

실험 결과는 `results/etf765_tags_202609/discontinued/<RUN_ID>/`에 저장한다. 설정·공시 해시·셀·결정은 `frozen-*.json`, 요약은 `summary-*.csv`다. 보류가 있으면 저장 후 오류로 종료한다. 기존 ID를 재사용하지 않는다.

[보관 브랜치](https://github.com/shhan0101/final_project_dart/tree/codex/archive-before-cleanup)의 `experiments/segments`에서 `.\legacy.cmd audit_discontinued22.py RUN_ID`로 고정본의 원문 금액과 반례를 확인한다. 검산 파일은 저장소의 `outputs/<RUN_ID>/`에 기록한다. 이 옵션은 일반 실시간 배치의 기본 경로에 영향을 주지 않는다.

## 결과를 찾는 순서

[공통 경로](../revenue_extraction/pipeline_paths.py)의 `PIPELINE33/<RUN_ID>/`에서 접두어로 찾는다. 실행 ID는 영문자·숫자·밑줄·하이픈으로 구성한다.

1. `cohort-*.json`에서 대상과 설정을 확인한다. ETF의 금융 원표는 `finance-*.json`, 처리 제외 종목 코드는 cohort의 `unavailable`에 있다.
2. `packets-*.json`은 회사별 입력, `reviewed-*.json`은 1차 선택 또는 직행 인계다. 준비만 한 실행에는 reviewed가 없을 수 있다.
3. `config-*.json`과 같은 이름의 폴더에서 종목코드별 2차 결과를 찾는다. 설정과 코드 해시가 달라지면 다른 폴더가 생길 수 있다.
4. 3차 결과는 `composition/<종목코드>/`, 오류·검토 기록은 `recovery3/<종목코드>/`에서 찾는다. 3차 대상이 아닌 회사는 2차 결과를 확인한다.

실행이 끝나면 입력 근거와 설정, 결과 해시를 보존하고 평가 산출물은 별도로 저장한다. 재실행 전에 [한계와 개선사항](limitations.md)을 확인한다.
