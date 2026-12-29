# 매출 추출 Supervisor 실험

## 일괄 탐색과 추가 후보 요청

기존 6개사 입력에 `--batch-search`를 사용한다. 병렬 실험과 별도로 저장하며 기본 배치 동작은 유지한다.

```powershell
& .\experiments\segments\.venv\Scripts\python.exe -B -X utf8 -m experiments.multi_agent.bench_routed5 NEW_ID --live --six --batch-search
```

Python이 최초 후보의 메타데이터와 미리보기를 최대 32개 제공한다. Finder는 한 표가 충분하면 한 개만 선택한다. 추가 근거가 필요하면 기존 후보 중 유지할 ID와 검색어를 반환한다. Python은 공시 색인에서 이미 제시한 표와 열람한 표를 제외하고 숫자가 없는 설명표까지 최대 16개를 추가로 찾는다. 새 후보가 있을 때만 Finder를 한 번 더 호출한다. 추출에 전달할 원문은 한 라운드에 합계 0~4개다. 각 표의 행은 기존 열람 길이 제한을 따른다.

사업부가 없는 경우 전사 제품표를 직접 검산할 수 있다. 첫 세부 탐색은 양수 사업부를 일괄 처리한다. 이후에는 Supervisor가 검산 후보 미확보 사업부 중 추가 탐색 대상을 정하고 한 번에 위임한다. 이미 열람한 표는 Supervisor가 `reuse`로 지정한 경우에만 다시 후보에 넣는다. 검산 기준은 기존과 동일하다.

## 6개사 시간 비교

HD현대를 포함하려면 동일한 기간과 모델로 고정한 `h1_dual5_v1_inputs` 및 `h1_hd267250_inputs`를 준비하고 두 버전을 순서대로 실행한다. 각 명령은 유료 모델을 호출한다.

```powershell
$py = ".\experiments\segments\.venv\Scripts\python.exe"
& $py -B -X utf8 -m experiments.multi_agent.bench_routed5 NEW_ID --live --six
& $py -B -X utf8 -m experiments.multi_agent.bench_routed5 NEW_ID --live --six --parallel
```

각 결과의 `elapsed_s`는 회사별 인덱싱부터 추출과 검산까지 걸린 초다. 최상위 `elapsed_s`는 세 회사씩 동시에 처리하는 배치의 실제 경과시간이다. 입력 묶음 생성과 테마 매칭은 포함하지 않는다. 두 버전 모두 회사 동시 처리 수는 3이다. `--parallel`은 한 회사 안에서 사업부도 최대 세 곳씩 동시에 탐색한다.

## 사업부별 병렬 탐색 실험

기존 입력 묶음 `h1_dual5_v1_inputs`가 있는 환경에서 다음 명령으로 실행한다. 실행 ID는 매번 새로 지정한다. 기본 배치와 이전 실험 결과는 유지한다.

```powershell
.\experiments\segments\.venv\Scripts\python.exe -X utf8 -m experiments.multi_agent.bench_routed5 NEW_ID --live --parallel
```

- Supervisor는 매번 같은 행동 목록(`select`, `detail`, `finish`)을 받는다. 전사 금액(`total`), 확정 사업부(`root`), 출처(`origin`), 후보와 검산 이력을 읽고 작업과 대상(`targets`)을 직접 지정한다. Python은 잘못된 계획을 실행하지 않고 사유를 반환해 한 번 재판단을 요청한다. 유효한 결정은 `decisions`에 기록한다.
- 전사 매출만 있으면 사업부와 조정액의 합계를 전사액과 대조한다. 두 차례 탐색 후에도 적합한 사업부가 없을 때 Supervisor가 `assume_single=true`를 명시하면 전사를 임시 상위 항목으로 쓴다. `origin=assumed_single`은 사업부 미확보를 뜻한다. 두 시도 모두 응답 미완료이면 적용하지 않는다.
- 회사는 순차 실행하고 지정한 양수 사업부는 동시에 최대 세 곳씩 탐색한다. 검산 후보가 없는 부문의 재탐색 여부는 Supervisor가 결정한다. 사업부당 최대 두 번이다. 세부합이 허용 오차를 넘어 상위 금액을 초과하거나 공시 기타와 미분류 잔여의 합이 상위 금액의 30% 이상이면 제외한다.
- Supervisor가 유효 후보 중 최종 채택할 항목을 정한다. 회사당 최대 네 라운드이며 여러 사업부의 동시 탐색을 한 라운드로 센다. 토큰 한도는 다음 작업 시작을 제한하는 기준으로 진행 중인 호출과 최종 판단 비용은 추가될 수 있다.

## 기존 5개사 실험

기존 `run.cmd`와 독립적으로 실행한다. 대상은 기존 33개사 중 CJ, 삼성전자, SK하이닉스, 와이씨켐, 효성티앤씨의 2026년 반기보고서다. 추출기와 비교기는 별도 프로세스다. 한경 자료와 테마 결과를 읽지 않는다.

```powershell
$py = ".\experiments\segments\.venv\Scripts\python.exe"
uv run --offline --python $py python -B -X utf8 -m experiments.multi_agent.bench_supervisor NEW_ID inputs
uv run --offline --python $py python -B -X utf8 -m experiments.multi_agent.bench_supervisor NEW_ID baseline --live
uv run --offline --python $py python -B -X utf8 -m experiments.multi_agent.bench_supervisor NEW_ID supervisor --live
uv run --offline --python $py python -B -X utf8 -m experiments.multi_agent.compare_supervisor NEW_ID
```

새 ID를 사용한다. 가운데 두 명령은 OpenAI API를 호출한다. 첫 명령에서 공시와 XBRL 전사 매출, 확보된 사업부, 기간과 표본을 해시로 고정한다. 기존 방식은 기존 1·2·3차 함수를 호출한다. 신규 방식은 공통 입력 중 공시 식별자와 매출 근거를 사용하며 기존 방식의 에이전트 응답이나 후보 순위는 읽지 않는다. 결과는 `PIPELINE33/NEW_ID_*`에 저장하고 비교기는 `outputs/period10_1225/NEW_ID.html` 및 해시를 붙인 JSON을 만든다.

## 상태와 권한

```mermaid
flowchart TD
    X[고정한 DART 전사 매출과 사업부] --> S[회사별 LangGraph State]
    S --> O{Orchestrator}
    O -->|select| A[표 선정 담당]
    O -->|detail| B[세부매출 담당]
    A --> C[공통 표 검색 담당]
    B --> C
    C --> D[요청한 담당자가 선택표를 읽고 셀 제안]
    D --> V[Python 자동 검산]
    V --> S
    O -->|finish| F[채택 ID 원문 재검증과 중복 검사]
    F --> J[고정 JSON]
```

회사마다 Session과 State를 독립 생성한다. State에 상위 매출, 후보, 검산 이력, 라운드, 위임 계획과 최종 결과를 둔다. 원표 전체와 열람 좌표, 토큰 원장은 회사 세션에 둔다. 총괄 모델은 요약된 후보와 검산 결과를 보고, 검색 모델은 질의별 상위 32개 미리보기에서 최대 4개 표를 고른다. 담당자는 표당 앞 6,500자 이내에서 셀을 제안한다. 표 선정과 세부매출은 같은 위임 코드를 쓰고 지시문과 허용 대상이 다르다. 최대 4회 위임하고 누적 11만 토큰부터 다음 총괄 호출에서 종료를 요청한다. 진행 중인 호출을 끊는 한도는 아니다.

검산된 XBRL 상위 매출은 잠근다. 같은 사업부에서 복수 표는 귀속 확인에만 쓰고 여러 금액표를 합산하지 않는다. 최종 저장은 전사 합계와 원표 구성·세부 좌표까지다. 기존 3차의 외부매출 전환, 테마 비중 산출, 테마 매칭은 신규 경로에 포함하지 않았다.

## 개발 표본 결과

### 에이전트 귀속 실험

현재 `supervisor` 실행은 `_supervisor_v4`에 저장된다. Python은 공시 근거 셀 열람 여부, 기간·합계·중복과 기존 잔여 한도를 확인한다. 사업부명이나 품목명이 근거 행에 포함되는지는 검사하지 않는다. 세부 에이전트가 귀속을 제안하면 Orchestrator가 근거 행과 미분류 잔여를 보고 후보 ID를 채택한다. 검색 결과는 제시된 표 ID 중에서만 선택한다.

비교 페이지는 `outputs/period10_1225/NEW_ID-agent.html`이다. 같은 ID의 v2·v3가 있으면 사용량을 함께 표시한다. 아래 기록은 동일한 개발 표본에서 각 1회 실행한 결과다.

| 방식 | 호출 | 총 토큰 | 삼성전자 세부 품목 |
|---|---:|---:|---:|
| v2 문자열 대조 | 32 | 104,163 | 2 |
| v3 에이전트 귀속 | 29 | 99,664 | 1 |
| v4 에이전트 귀속 및 부분 채택 보완 | 20 | 60,234 | 4 |

v3에서는 상위 매출과 차이가 남는 후보를 총괄 모델이 제외했다. v4는 미분류 잔여를 별도로 전달하고 확인한 품목만 채택하도록 했다. 모델의 귀속 설명은 원문과 구별해야 한다. 삼성전자 T38 R3C2에는 DRAM과 NAND Flash가 나열되어 있고 메모리 반도체라는 표현은 별도 DS 부문 본문에서 확인된다. 원문 셀의 존재가 모델 설명의 정확성을 보장하지 않는다.

### 이전 실행

`h1_dual5_v1`의 기존 방식은 36회 265,270토큰, 첫 실험은 33회 102,483토큰이었다. 첫 실험에서 CJ 검색 응답이 잘리고 와이씨켐의 표가 검산을 통과하지 못했다. 출력 예산, 승인 ID 제한, 인접 주석과 귀속 근거 검사를 보완한 두 번째 실험은 32회 104,163토큰이었다. 두 번째 실행도 삼성전자의 메모리와 디스플레이 패널 귀속을 확인하지 못했다. 기존 방식의 외부매출 전환 전 원표와 비교했으며 최종 비중까지 같은 결과임을 의미하지 않는다.

비용은 입력 100만 토큰당 0.10달러, 출력 0.50달러의 프로젝트 추정값이다. 첫 실험과 수정 후 실행은 모두 기록에 포함된다. 개발 표본 비교를 일반화 성능으로 해석하지 않는다.
