# 1차 사업부 매출표 선택 v1

2026년 9월 누적 공시에서 1개 기업당 원문 표 하나를 선택한다. **다음 단계에 넘기는 값은 선택 번호, 공시 표 ID, 표 전체 XML과 검증 상태다.** 행·열 이름을 새로 쓰거나 세부매출을 추정하지 않는다. 사업부별 표시 요약과 한경 비교는 별도 후처리다.

## 확정 기준

| 구분 | 기록 |
|---|---|
| 사용자 검토 결과 | 30/30. 사용자가 알려준 판정이며 브라우저 채점 기록은 저장소에 포함하지 않음 |
| 표본 | 기존 50개사와 중복 없는 임의 30개사. 코스피 4개사, 코스닥 26개사 |
| 탐색 결과 | 후보 199개, 기업당 평균 6.63개 |
| 호출 61회 | 최초 선택 30회, 강제 선택 1회, 확인 30회, 대안 재선택 0회 |
| 표 선택 | 최초 29건과 강제 선택 1건 모두 확인 단계에서 유지 |
| 수치 검산 | 25건은 구성 합계가 맞는 해석이 최소 하나 있음. 5건은 전사액이 표에 있음만 확인 |
| 한경 비교 가능 범위 | 30건 전사액, 20건 사업부 행. 10건은 사업부 행이 없음 |
| 재현 테스트 | 고정 응답을 사용해 후보 묶음 해시와 30개 선택 원문 해시가 일치 |

30/30은 이번 검토 표본에 대한 결과다. 모든 사업부의 금액이 한경과 일치했다는 뜻으로 사용하지 않는다. 표본은 [random30.sample](../../../experiments/segments/random30.py#L21)에서 종목코드 중복을 제거하고 양의 누적 매출이 있는 기업을 시드 2026121730으로 섞어 뽑았다. 공시 본문에서 공백을 제거한 뒤 중단영업·영업중단·중단사업·사업중단 또는 discontinued operation 관련 표현이 보이면 제외했다. 30개사를 확보할 때까지 145개사가 이 조건으로 빠졌다. 과거 사례나 금액이 없는 주석도 제외될 수 있다. 개별 공시 실행에서는 이 표본 필터를 적용하지 않는다.

## 처리 흐름

```mermaid
flowchart TD
 A[DART 분기보고서 XML] --> B[연결 우선 전사 누적매출과 범위 확인]
 B --> C[표별 매출 구조 및 XBRL 문맥 검사]
 B --> D[전사액을 여러 표시 단위로 검색]
 C --> E[동일 구성은 가장 정밀한 표 우선]
 E --> F[원표별로 묶고 번호 한 개 부여]
 D --> F
 F --> G[기업 정보와 사업 개요와 금액을 가린 표 전체]
 G --> H[선택 에이전트]
 H -->|0| I[강제 선택 1회]
 H -->|유효 번호| J[선택 표만 확인]
 I --> J
 J -->|적합| K[유지]
 J -->|명백히 부적합| L[나머지 후보만 한 차례 심사]
 L -->|대안 있음| M[교체]
 L -->|대안 없음| N[원표 보존 및 미확인 표시]
 K --> O[원문과 선택 근거 저장 및 해시 고정]
 M --> O
 N --> O
 O --> P[공시 기반 표시 요약 별도 저장]
 P --> Q[평가 전용 한경 비교 및 수동 채점]
```

### 1. 전사액과 후보 생성

- [stage1.build](../../../experiments/segments/stage1.py#L27)는 [period_gate.statement](../../../experiments/segments/period_gate.py#L11)로 전사액을 읽는다. 연결 재무제표를 우선하고 별도 범위를 구분한다. CFY2026dTQA만 기준값으로 쓴다. 7~9월 단독 실적이나 반기 차감은 쓰지 않는다. 최초 배치가 사용한 기존 전사액과 재계산한 범위·금액은 30개사 모두 같았다.
- [scan과 inspect](../../../experiments/segments/all_table_candidates.py#L125)는 XML 표의 가로·세로 구조와 내장된 ACODE, ACONTEXT의 기간·축·멤버를 검사한다. 별도 XBRL ZIP을 다운로드하지 않는다. [금액 검색](../../../experiments/segments/revenue_text_search.py#L21)은 전사액을 단위별로 환산해 절사·반올림 표시와 일치하는 표도 찾는다. 구성 내역이 맞는지와 숫자가 한 번 등장했는지는 다르다.
- [payload](../../../experiments/segments/choose_filing_table.py#L54)는 범위와 축을 검사하고 [대표 표 선택](../../../experiments/segments/merge_filing_tables.py)으로 이름·조정·금액 구성이 같은 해석 중 정밀한 것을 우선한다. 총액이 같아도 구성이 다르면 별도 후보다. 하나의 표가 다른 유효한 해석 때문에 남을 수 있다.
- [prepare](../../../experiments/segments/table_only_preview.py#L36)는 실제 원표 ID별로 다시 묶고 1부터 번호를 매긴다. 회사명·종목코드·범위·기간, 사업 개요 최대 2,000자, 금액과 비율을 가린 표의 모든 행을 보낸다. 병합 셀은 ↖로 표시한다. 원본 XML과 금액은 Python에 남긴다.

### 2. 모델이 고르는 것

실제 사용한 지시는 [공통 기준과 확인·재선택](../../../experiments/segments/segment_gate.py), [최초·강제 선택](../../../experiments/segments/random30.py#L14)에 있다. 기존 run_review나 과거 50개사 프롬프트를 호출하는 경로와 구분한다.

1. 상위 사업부, 순매출·외부매출 또는 연결조정이 명확한 표를 우선한다. 자회사·법인·브랜드명과 구체적인 제품군, 서비스, 단일 사업도 허용한다. 손익 항목이 함께 있어도 매출을 구분할 수 있으면 된다.
2. 최초 모델이 0을 내면 같은 입력을 독립적으로 심사한다. 강제 선택의 허용 목록에 0은 없다. 동구바이오제약은 이 경로로 1번 T162를 선택했다.
3. 확인 모델은 선택 표 하나만 본다. 세부 제품이 부족하다는 이유로 제외하지 않는다. 명백히 부적합한 경우만 0을 반환한다.
4. 확인 결과가 0이면 원표와 동일 XML을 제외한 후보에 한해 한 번 더 고른다. 대안도 없으면 기존 원표에 unconfirmed를 붙인다. 최초 후보 자체가 없으면 오류를 반환한다.
5. 응답 형식은 number 정수 한 개를 담은 객체다. Python이 허용 번호와 원표를 검증한다. 모델은 gpt-6-luna, 최대 출력 1,000토큰, 자동 재시도 0회, 병렬 작업 5개다. 요청 해시가 같은 기존 응답이 있으면 재사용한다.

### 3. 결과와 평가의 경계

[handoff](../../../experiments/segments/segment_gate.py#L58)에서 number는 해당 기업의 후보 번호, table은 공시 내부 표 ID, raw는 원본 XML, checked는 구성 검산 후보 존재 여부다. status는 kept, reselected, unconfirmed 중 하나다. 다음 단계 경로만 기록하며 2차 추출과 테마 매칭은 실행하지 않는다.

[표시 요약](../../../experiments/segments/random30_summary.py)은 같은 이름에 해당하는 원문 셀을 합쳐 비교용 해석을 만든다. 여러 해석이 있으면 화면에서 바꿔 볼 수 있다. 전사액만 확인된 5개사는 누적 열의 소계와 합계를 그대로 보여주므로 중복 합산하면 안 된다. [비교 화면](../../../experiments/segments/evaluate_random30.py)은 원 실행과 표시 요약 해시가 고정된 후에만 한경 FS-Q를 읽는다. 브라우저 채점값과 한경 자료는 모델, 표 선택, 재현 테스트에 사용하지 않는다.

## 실행과 재현

저장소 루트 아래 `data/dart_xml_20261212/main/종목코드/접수번호.xml`에 해당 공시가 있어야 한다. Python 3.11 이상과 [의존성](../../../experiments/segments/requirements-stage1.txt)을 사용한다. 다음 명령은 PowerShell 기준이다.

```powershell
Set-Location experiments/segments
python -m pip install -r requirements-stage1.txt
python -m unittest test_all_table_candidates test_choose_filing_table test_merge_filing_tables test_revenue_text_search test_explore_filing_table test_segment_gate
python stage1.py --replay
python stage1.py --filing 058970 20261116001249 엠로
```

- `--replay`는 네트워크를 차단하고 [재현 파일](../../../experiments/segments/stage1_replay.json)의 공시 ID·해시와 고정 응답 번호를 사용한다. 공시부터 다시 탐색해 모델 입력 해시, 응답 순서, 최종 표 ID와 원문 해시를 확인한다. 새 추론의 성능 평가에는 사용할 수 없다.
- `--filing`은 후보를 생성한다. 실제 선택까지 실행하려면 저장소 루트 .env의 OPENAI_API_KEY를 설정하고 명령 끝에 `--live`를 붙인다. 이 경로는 재현 파일을 읽지 않는다. 출력은 `results/all_table_candidates/stage1_v1` 아래에 저장한다.
- 과거 실험 배치와 비교 화면 생성기는 로컬 고정 파일에 의존한다. Git에는 원문 자료, API 키, 실행 캐시, 평가 파일과 채점 결과를 넣지 않는다. 새 환경에서 원문 없이도 합성 입력 단위 테스트를 실행할 수 있다.

### 고정 식별자

- 후보 묶음 SHA-256 `639e64b41e6d8060708c013416af0bf2e29a1000c0ca38a8d9ee8defbe71e9e6`
- 최초 30개사 선택 결과 SHA-256 `1b9add03a7a6e80fb817454a3a5784fc1ce06fd03295e4803f6c908d25eafc53`
- 표시 요약 SHA-256 `3a129ce73a6972b246aca50276f68548ee64ecd8d22b6a57b1eb4bc7aeb27010`
