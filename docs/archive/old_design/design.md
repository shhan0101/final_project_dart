# DART 사업부별 매출 추출 · XBRL 검증 파이프라인 — 설계

## 2026Q3 표본 구현

### 공시 기준 50개사 결과 및 검토 태그

기존 공시 인덱스와 고정된 모델 응답을 사용한다. experiments/segments에서 `python epic200/tree50.py finalize`로 [공시 기준 결과](../../../experiments/segments/results/epic200/2026Q3/tree50/filing_first/report.md)를 다시 생성한다. [공시 검산 단계](../../../experiments/segments/epic200/filing_first.py)는 병합된 행의 금액 셀을 한 번씩만 읽고 총계와 대조한다. 조정 전후 산식, 기타수익의 구성, 태그 없는 외부매출 행은 공시 내부 산식과 연결액이 맞는 경우에만 사용한다. 기존 grade_tree.py는 이전 실험 재현용이다.

filings.json을 확정한 뒤 에픽 누적액과 비교한다. BALANCED는 전사 합계 오차 0.1% 이내만 의미한다. 비교 차이는 review.sqlite의 human_review에서 검토하며 decision 테이블에 receipt와 digest를 함께 기록한다. 동일 결과를 재생성해도 결정은 남는다. 검토 대상 데이터가 바뀌면 새 digest에 대해 다시 PENDING이 된다. 공시 금액을 비교값으로 교체하지 않는다.

### 코스피 200 에픽 매출 대조

개선판은 [비교 DB](../../../experiments/segments/epic200/reconcile.sql)에 규칙 결과와 미해결 경로를 분리한다. 병합된 상위 부문의 소계는 자식 합을 확인한 후 한 번만 사용한다. 보충 자료인 사업 내용 표를 보고부문 주석으로 승격하지 않는다. [AI 검토](../../../experiments/segments/epic200/review_agent.py)는 미연결 행 ID, 분류 범위, 공시 인용문과 제품명을 제안한다. 누적 분기, 원본 금액, 중복, 인용 근거는 코드가 다시 확인한다. [결과 집계](../../../experiments/segments/epic200/summarize.py)는 agent_result에 검토 후보와 토큰별 비용을 저장하고 확정 매출 표를 수정하지 않는다.

[에픽 추출 및 검산 규칙](../../../experiments/segments/epic200/README.md)과 [로컬 DB 스키마](../../../experiments/segments/epic200/schema.sql)를 사용한다. 원본은 종목 목록으로 제한한다. FS-Q의 단일 분기 합계 검산과 1~9월 DART 누적 금액 대조를 구분한다. 에픽의 사업부 후보는 DART 운영 DB의 확정 부문으로 자동 승격하지 않는다. 분기 열이 없는 기업도 `epic_2026q3_review`에 남긴다.

### Agent 2의 선택적 공시 조회

FastAPI와 CLI가 같은 Python 실행 경로를 사용한다. LangChain은 OpenAI 모델에 프롬프트를 전달하고 구조화된 Decision 응답을 파싱한다. LangGraph의 StateGraph는 제품 표 → 사업 개요 → 모델 판단 → 선택 도구 또는 검증 순으로 실행한다. 선택 도구는 모델 판단으로 돌아가며 검증 실패는 한 번만 재시도한다. SQLite의 완료 기록을 이용한 재개 단위는 기업 한 곳이다.

[Python MCP 실행 방법](../../../experiments/segments/kospi200/HYBRID.md)에 따라 기존 검산 결과에서 사업부를 읽는다. 이 실행 경로는 Agent 1의 매출 추출 및 검산 단계와 독립적으로 실행할 수 있다. 아래에 나오는 매출 탐색용 MCP 도구 다섯 가지는 별도 설계안이다.

공시 한 건마다 로컬 stdio MCP로 제품 표와 사업 개요를 읽는다. 모델은 구조화된 응답으로 부문 설명 조회, 매출·수주 조회, 분류 종료 중 하나를 선택한다. Python 클라이언트가 접수번호를 고정하고 선택된 도구를 하나씩 호출한다. 각 추가 도구는 기업당 한 번만 허용한다. 종료 시 부문 ID와 테마 목록, 실제로 조회한 문구와 인용의 일치를 검증한다. 근거가 부족하면 매칭을 비워 둔다.

별도 themes.sqlite의 runs에는 접수번호, 종목코드, 회사명, 실행 조건 해시, 모델명과 조회 경로가 들어간다. matches에는 부문별 테마, 관련성, 이유, 인용문과 출처 도구가 들어간다. 기업별로 두 테이블을 한 트랜잭션에서 갱신한다. 원본 매출 DB와 과거 실험 DB는 변경하지 않는다.

실시간 수집 모드인 `collect.py --live`는 공시 한 건마다 규칙 추출 → 필요 시 Agent 1의 셀 선택 → Python 검산 → Agent 2의 사업부별 테마 매칭 → 응답 검증 → SQLite 저장 순으로 동작한다. 테마 사전 매칭 단계가 없으며, 22개 테마는 선택 가능한 분류 목록이다. 매출과 매칭 결과를 하나의 트랜잭션으로 저장한다. 기업 분석은 별도 시스템에서 수행한다. 테마 API는 교체 가능하고 CLI에는 OpenAI 호환 예시를 구현했다.

[실험 실행 가이드](../../../experiments/segments/README.md)와 [실제 SQLite 스키마](../../../experiments/segments/schema.sql)를 기준으로 30개사를 처리한다. 아래 본문은 전체 시스템 설계안이다. 실험에서는 별도 주석을 보조로 사용하며 메리츠금융지주의 지표는 순이자손익으로 구분한다. XML_ONLY는 부문별 XBRL이 없다고 확정할 수 없는 원문 검산 건이다. 테마 분류는 셀 선택과 별개로 실행한다. 테마 제공자는 미정이고, 원문 근거가 확인된 판단만 theme_matches에 저장한다. 부분·간접 관련 매출은 테마에 전액 귀속하지 않는다.

> `TODO`는 아직 정하지 않은 값이고, `(제안)`은 기본값으로 제안한 값이다. 확정되면 표시를 지운다.

## 목표

코스피 기업의 정기보고서 한 건(접수번호)에서 **연결 기준 보고부문별 매출**을 뽑고, 그 값이 원문과 맞는지 검증해 DB에 저장한다.

- **XBRL은 검증 대상이고, 원문은 정답 기준이다.** XBRL 값이 원문과 다르거나 XBRL에 값이 없으면 그 사실을 기록한다.
- 모든 금액은 원문 표의 셀까지 되짚을 수 있어야 한다.
- 회사가 쓰는 부문명을 그대로 보존한다.
- 현재 범위는 검증 결과와 근거를 저장하는 데까지다.

## 3단계 추출 구조

싼 방법부터 시도하고, 앞 단계가 부족할 때만 다음 단계로 넘어간다.

| 단계 | 방법 | 넘어가는 조건 |
|---|---|---|
| 1. XBRL | XBRL 인스턴스에서 부문 축·멤버가 달린 매출 fact를 읽는다. | 부문 fact가 없거나, 원문과 대조할 셀을 찾지 못함 |
| 2. 원문 XML 규칙 | 키워드로 부문 주석 표를 찾고, 표를 파싱하고, 숫자 검색으로 셀을 찾는다. | 표를 못 찾음, 표 구조를 해석하지 못함, 검산 실패, 매출 기준이나 단일부문 여부가 문단에만 있음 |
| 3. 에이전트 | LLM 에이전트가 읽기 전용 도구로 원문을 탐색해 비교할 표와 셀을 고른다. | 재시도 한도까지 실패하면 `UNVERIFIED`로 보류 |

**어느 단계에서 뽑았든 금액은 Python이 원문 셀에서 직접 읽고, 같은 검산을 거친다.** 에이전트는 셀 ID만 고르고 숫자를 만들지 않는다.

```mermaid
flowchart TD
    A["접수번호 · 대상 기간"] --> B["수집 · 원문 XML + XBRL ZIP"]
    B -->|다운로드 실패| X["실패 종료 · 재실행 대상"]
    B --> C["1단계 · XBRL 부문 fact 추출"]
    C --> D["2단계 · 원문 XML 규칙 파싱"]
    D -->|표·셀 확정| V["Python 검산 · XBRL 대조"]
    D -->|규칙으로 부족| E["3단계 · 에이전트 탐색"]
    E --> V
    V -->|검산 실패 · 재시도 한도 미만| E
    V -->|판정 완료| G["DB · 결과와 근거 저장"]
    V -->|재시도 한도 도달| H["DB · UNVERIFIED 보류"]
```

1단계 결과는 2단계의 입력이 된다. XBRL 값이 있으면 그 숫자를 원문 표에서 검색해 셀 위치를 빠르게 찾는다.

LangGraph가 공시 한 건의 상태와 단계 전환, 재시도를 관리한다. 공유 상태는 다음과 같다.

- `rcept_no`, `period`(시작일·종료일)
- `xbrl_facts`: 1단계 결과
- `candidate_table_ids`, `selected_cells`
- `method`: `xbrl` / `xml_rule` / `agent`
- `open_questions`: 검산이 실패한 이유 (에이전트에게 전달)
- `retry_count`: 에이전트 재시도 횟수. 한도는 **2회** (제안)

## 단계별 상세

### 0. 수집

- 같은 접수번호의 원문 XML(공시서류원본파일)과 XBRL ZIP을 가져온다.
- **다운로드 실패**(네트워크, 한도 초과, 5xx)와 **자료 없음**(XBRL 미제출)을 구분한다.
  - 다운로드 실패는 실패 종료로 남겨 재실행 대상으로 둔다.
  - XBRL이 없는 건 정상 경로다. 1단계를 건너뛰고 2단계로 간다.
- 회사명, 제출일, 보고 기간도 공시에서 읽는다.

### 1단계 · XBRL

- 매출 fact의 concept, context, 기간, 연결 범위, 축·멤버, 단위, `decimals`를 읽는다.
- 회사 확장 멤버는 원래 ID와 **라벨 링크베이스의 한글 라벨**을 함께 보존한다. 이 라벨로 원문 표 행 이름과 짝을 맞춘다.
- fact를 전체 매출, 보고부문, 제품, 지역, 소계, 연결조정으로 구분한다. 보고부문 축(`OperatingSegmentsAxis` 계열) 외의 축은 부문 행으로 쓰지 않는다.
- 기간 선택:
  - 12월 결산사의 3분기 누적 요청이면 당기 1~9월 값을 고른다.
  - 다른 결산월은 실제 회계기간으로 판단한다.
  - 전기(비교기간)와 3개월 값은 부문 행으로 쓰지 않는다.

### 2단계 · 원문 XML 규칙

1. **표 찾기**: 연결재무제표 주석 안에서 제목에 ‘영업부문’, ‘부문정보’, ‘부문별 보고’가 들어간 절의 표를 고른다. 별도재무제표 주석은 제외한다.
2. **표 파싱**: 병합 헤더를 펼쳐 각 셀에 결정적인 ID(`{rcept_no}:T{n}:R{r}C{c}`)를 붙이고, 행 머리와 열 머리를 붙인다.
3. **셀 찾기**:
   - XBRL 값이 있으면 그 숫자를 표 안에서 검색해 위치를 정한다.
   - 없으면 행·열 머리에서 "매출", "당기", "누적" 같은 키워드와 부문명으로 셀을 고른다.
4. **기준 판단**: 열 머리나 표 바로 아래 각주에서 "외부고객", "내부매출", "부문간"을 찾아 `basis`를 정한다.
5. **단일부문 판단**: 주석 문단에 "단일 영업부문"/"단일의 보고부문" 같은 표현이 있으면 `SINGLE_SEGMENT` 후보로 둔다.

다음 중 하나라도 해당하면 3단계로 넘긴다.

- 후보 표가 없거나 둘 이상이라 고를 수 없음
- 행/열 머리를 확정하지 못함 (예: 부문이 열 방향, 3단 이상 병합 헤더)
- 검산 실패
- `basis`를 정하지 못함

### 3단계 · 에이전트

- LLM 에이전트 **하나**가 읽기 전용 도구로 원문을 탐색한다.
- 입력: 접수번호, 대상 기간, 1·2단계 결과, 넘어온 이유(`open_questions`).
- 역할: 비교할 표와 셀, 매출 기준, 단일부문 여부를 고르고 이유를 남긴다. **숫자를 출력하지 않는다.**
- 재시도할 때는 검산이 실패한 이유를 질문으로 바꿔 넘긴다. 예: "부문 합계가 연결총액과 12,345 차이 남. 내부거래 조정 행을 찾아라."

출력 스키마:

```json
{
  "table_id": "string",
  "section_path": ["III. 재무에 관한 사항", "3. 연결재무제표 주석", "27. 영업부문"],
  "segments": [{"segment_name": "원문 그대로", "cell_id": "string", "row_type": "segment|subtotal|adjustment|total"}],
  "basis": "external|including_intersegment|unknown",
  "single_segment": false,
  "single_segment_quote": "단일부문이면 근거 문장",
  "reason": "선택 이유"
}
```

### 검산과 판정 · Python

모든 단계의 결과가 여기를 거친다.

- 원문 셀 숫자를 직접 읽어 통화, 부호(괄호와 △는 음수), 단위를 맞춘다.
- 허용 오차는 **표시 단위의 ±0.5** (제안)이다. 예: 백만원 단위 표면 ±500,000원.
- 부문 합계에 공시된 내부거래 조정액을 반영해 연결총액과 대조한다.
- 원문 값과 XBRL 값을 같은 기간, 부문, 연결 범위, 기준끼리 비교해 상태를 정한다.

## 읽기 전용 MCP 도구 (3단계 에이전트용)

> `TODO: 이번 작업 범위에 도구 구현이 포함되는지 확정`

| 도구 | 반환 내용 |
|---|---|
| `get_statement` | 접수번호·연결 범위·재무제표 종류에 해당하는 표와 기간별 열 |
| `query_xbrl_facts` | fact ID, 금액, 단위, 정밀도, 기간, 축·멤버, 한글 라벨 |
| `search_tables` | 목차 범위와 검색어에 맞는 후보 표 ID, 제목, 상위 절 |
| `read_table` | 행·열과 병합 헤더, 셀 ID, 원문 숫자, 단위, 각주 |
| `read_context` | 표 전후 문단, 연결 범위·부문 정의·내부거래 설명, 원문 링크 |

2단계 규칙 코드도 같은 파싱 함수를 쓴다. 그래서 규칙과 에이전트가 같은 표·셀 ID를 본다.

## DB

### 사업부 매출과 비중

실험 DB는 원문 셀을 보존하는 segment_revenues와 금액 구성을 담는 segment_amounts를 cell_id로 연결한다. segment_weights에서 두 테이블과 공시를 함께 조회한다. 기존 DB는 다음 수집 때 해당 접수번호의 행을 생성한다. 예전 스냅샷은 자동 변경하지 않는다.

| weight_basis | 비중 계산에 쓰는 값 |
|---|---|
| EXTERNAL | 직접 공시된 외부고객 매출 |
| CALCULATED_EXTERNAL | 같은 기간과 부문의 총매출에서 내부매출을 빼고 합계 검산을 통과한 값 |
| GROSS | 내부거래 포함 부문 매출. 합계 조정액은 임의로 배분하지 않는다 |
| UNKNOWN | 제거 여부를 확인하지 못한 공시 부문 금액을 조정 전과 같은 방식으로 합산한다 |
| NET | 공시 순매출. 외부매출과 별도 구분한다 |
| NET_INTEREST | 순이자손익. 매출과 별도 비교한다 |
| INCOMPLETE | 누락, 검산 실패 또는 기준 혼합으로 비중을 계산할 수 없다 |

각 접수번호 안에서 numerator_krw의 합계가 denominator_krw다. 분모가 0이거나 부문 금액이 미확정이면 segment_weight는 NULL이다. UNKNOWN은 제거 여부가 불명확하다는 뜻으로 금액 누락과 구분한다. gross_krw, internal_krw, external_krw는 미확인 시 NULL이고 명시된 0은 보존한다. source_cells에서 원본을 찾을 수 있다. 테마 중복으로 분모가 부풀지 않도록 매칭 이전에 부문 비중을 계산한다. theme_weights의 direct_weight는 직접 매칭에만 제공하며 서로 다른 테마 간 단순 합산하지 않는다. 기존 theme_revenue는 원문 금액 비교용이다.

### `filings` — 공시 정보

`rcept_no` (PK), `corp_code`, `corp_name`, `submitted_at`, `period_start`, `period_end`, `fiscal_year_end_month`, `xbrl_available`, `run_status`, `updated_at`

### `segment_revenues` — 매출 행

| 컬럼 | 내용 |
|---|---|
| `rcept_no`, `period_end` | 공시와 기간 |
| `segment_name_raw` | 원문 부문명 그대로 |
| `row_type` | segment / subtotal / adjustment / total |
| `scope` | consolidated / separate |
| `basis` | external / including_intersegment |
| `text_amount_raw`, `unit` | 원문 문자열과 단위 |
| `text_amount_krw` | 원문 값의 원 단위 환산. 미확인이면 NULL |
| `xbrl_fact_id`, `xbrl_member`, `xbrl_label` | 대응하는 XBRL fact. 없으면 NULL |
| `xbrl_amount_krw` | XBRL 값의 원 단위 환산 |
| `diff_krw` | `xbrl_amount_krw - text_amount_krw` |
| `method` | xbrl / xml_rule / agent — 셀을 확정한 단계 |
| `section_path`, `table_id`, `cell_id` | 원문 근거 |
| `status`, `status_reason` | 판정 |

**유일 키**: `(rcept_no, period_end, segment_name_raw, row_type, scope, basis)` — 재실행할 때 upsert한다.

### 상태 코드

| 코드 | 의미 |
|---|---|
| `XBRL_MATCH` | XBRL 값과 원문 값이 허용 오차 안에서 같음 |
| `XBRL_MISMATCH` | 같은 기간·부문·기준인데 금액이 다름 → **XBRL 오류 후보** |
| `XBRL_MISSING` | 원문에는 부문 값이 있는데 XBRL에는 없음 |
| `SINGLE_SEGMENT` | 단일부문 설명과 연결총액이 대응 |
| `BASIS_CONFLICT` | XBRL과 원문의 매출 기준이 달라 비교 불가 (각 기준대로 따로 기록) |
| `UNVERIFIED` | 원문 셀을 확정하지 못함 → 금액 NULL |

### 저장 규칙

- 미확인은 NULL, 공시된 0은 숫자 0으로 저장한다.
- 연결 주석이 ‘해당사항 없음’이고 별도 매출만 있으면 `scope = separate`로 표시한다.
- 단일부문은 회사의 설명 문장을 `status_reason`에 그대로 넣는다.
- 제품별·지역별 매출이나 연결총액을 부문 행으로 저장하지 않는다.
- 부문 아래 하위행(예: DX 아래 VD/MX)은 회사가 보고부문으로 정의한 행이 아니면 저장하지 않는다. `TODO: 하위행 보존 여부 확정`
- 정정공시 자동 감지는 후속 작업이다.

## 완료 검증

테스트는 사용자가 준 `TEST_FIXTURES_DIR`의 파일만 읽는다. 테스트 중에는 OpenDART를 호출하지 않는다.

| 사례 | 접수번호 | 기대 결과 |
|---|---|---|
| 우진 2026Q3 | 20261113000349 | XBRL에는 연결총액만 있다. 원문 연결 주석에서 원자력사업 23,353,894천원, 플랜트사업 6,689,527천원, 온도센서 및 계측기사업 등 71,951,636천원을 뽑는다. 합계 101,995,057천원이 연결총액과 맞고, 부문 행은 `XBRL_MISSING`, `method`는 `xml_rule` 또는 `agent`. |
| 삼성전자 2026Q3 | 20261116001482 | DX 누적 매출 152,731,608백만원을 연결 주석 27과 대조한다. 3개월 값과 제품별 매출 행은 저장하지 않는다. `TODO: 152,731,608의 기준(총매출 / 순매출) 확인` · `TODO: 나머지 부문 기대값과 상태 추가` |
| SK하이닉스 2026Q3 | 20261116001715 | 단일영업부문 설명을 근거로 연결매출을 대응시키고 `SINGLE_SEGMENT`로 기록한다. `TODO: 연결매출 기대 금액 추가` |
| 공통 | — | 같은 접수번호를 두 번 돌려도 행 수가 같다. 전기 열의 값은 저장되지 않는다. |
| XBRL 오류 (변조) | 우진·삼성전자 fixture 복사본 | XBRL ZIP 복사본에서 부문 fact 하나의 금액을 바꾸면 그 행이 `XBRL_MISMATCH`가 되고, `diff_krw`가 바꾼 만큼 나온다. 원본 fixture는 건드리지 않는다. |
| XBRL 오류 (실제) | 표본 실행으로 확보 | 아래 표본 평가에서 `XBRL_MISMATCH`로 나온 건을 사람이 원문과 대조해 진짜 오류인지 확인하고, 확인된 건을 e2e 사례로 추가한다. |

### 표본 평가 지표

표본은 코스피 기업의 2026년 3분기 보고서로 한다. 대상 목록은 OpenDART 공시검색 API에서 유가증권시장(`corp_cls=Y`) 분기보고서로 뽑는다. `TODO: 표본 크기 (제안: 무작위 50건)`

기업, 기간, 연결 범위가 같은 원문 표와 대조해 측정한다.

- 부문 누락 건수
- 금액 일치율
- 매출 비중 평균 절대오차 (%p)
- **단계별 해결 비율**: 1·2단계(규칙)로 끝난 건수 vs 3단계(에이전트)가 필요했던 건수. 에이전트를 넣은 효과의 근거가 된다.
- 에이전트가 고른 셀의 정답률 (사람이 확인한 표본 기준)

버틀러 비교값은 접근 가능한 표본의 교차 검증에만 쓴다. `TODO: 버틀러 정의`

## 참고 링크

- 원문: [우진](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261113000349) · [삼성전자](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261116001482) · [SK하이닉스](https://dart.fss.or.kr/dsaf001/main.do?rcpNo=20261116001715)
- [OpenDART 공시서류원본파일 API](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019003)
- [OpenDART XBRL 원본 API](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS003&apiId=2019019)
