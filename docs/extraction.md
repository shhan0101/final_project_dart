# 매출 추출

[목차](README.md) · [실행 방법](pipeline.md) · [검산식](validation.md)

## 전사 기준과 XBRL 분기

[전체 흐름도](pipeline_full.md#overview)에서 ①은 사업부 원표를 선택하고 적합성을 확인한다. ②는 [표 분류](pipeline_full.md#classification), 상위 금액 검산, 세부 사업 탐색과 종속기업 근거 수집을 맡는다. ③은 이 근거를 회사별로 묶어 판단한다. [XBRL 태그](pipeline_full.md#tags)와 중단영업 금액을 확인하는 전처리는 ①에 진입하기 전에 Python이 수행한다.

[reporting_routes.py](../experiments/segments/reporting_routes.py)는 ETF 명단과 고정된 전사매출 점검 자료를 대조한다. 원문 해시, 누적 기간, 연결·별도 범위, 통화, 전사금액, 근거 태그와 셀 위치를 확인한다.

| 상황 | 코드의 처리 |
|---|---|
| 일반 매출 | 같은 기간·범위의 전사매출을 검산 기준으로 사용 |
| 영업수익에 GrossProfit 태그 사용 | 점검 자료에서 해당 유형이고 영업수익 검증 근거가 있어야 통과. [프롬프트](../experiments/segments/revenue_route.py)는 영업수익을 찾도록 교체하며 영업이익·실제 매출총이익은 제외 |
| 외화 | KRW·USD·CNY 중 공시 통화 하나를 유지. 표시 배율만 통일하며 환율 변환은 하지 않음. 일부 필드명이 krw 또는 won이므로 currency를 함께 읽음 |
| 금융 손익형 | 고정한 손익계산서 근거 셀이 하나일 때 원표를 보관하고 금융 비중 1을 부여. 전사매출은 null |
| 부적합 | 기간·근거 불일치, 전사액 0 이하 등은 unavailable로 구분 |

[revenue_route.plan](../experiments/segments/revenue_route.py)은 사업부 축과 교차표에서 후보를 찾는다. 사업부와 조정액의 셀 검산을 통과하면 원표·부모 금액·차이를 2차로 넘긴다. 통과하지 못한 일반 기업은 1차에서 표를 다시 찾는다.

## 1차에서 원표 선택

[후보 탐색](../experiments/segments/stage1.py)과 [선택·적합성 확인](../experiments/segments/segment_gate.py)을 분리한다. 모델은 후보 번호를 반환한다. 재선택은 최대 2회, 1차 요청은 총 7회까지다. 후보 자체가 없으면 검토 사유를 남긴다. 표 종류와 사업부 금액 셀은 2차에서 판단한다.

## 2차에서 분류와 검산

[batch33_detail.py](../experiments/segments/batch33_detail.py)는 선택한 표를 원문과 대조한다. 1차 경유와 XBRL 직행 모두 같은 네 종류로 분류한다.

| 분류 | 다음 처리 |
|---|---|
| SEGMENT | 기존 검산값을 재사용하거나 사업부·조정액 셀을 추출해 검산한다. 양수 사업부별 세부표, 외부·내부매출 근거, 종속기업 귀속을 확인한다. |
| SEGMENT_PRODUCT | 사업부와 제품이 함께 있는 원표에서 [제품 매출 검산](../experiments/segments/product_recovery.py)을 시도한다. |
| PRODUCT | 제품표에서 제품 매출을 검산한다. 미완료 시 REVIEW로 기록한다. |
| OTHER | 직행 기업에 후보가 없을 때만 1차 후보 검색을 호출한다. 같은 원표를 제외하고 최대 2회 재선택한다. 마지막 선택은 OTHER를 제외한다. 대체표가 없으면 원표에서 나머지 세 종류 중 하나를 고른다. |

강제 분류는 표 종류만 결정한다. 교체한 사업부표에는 이전 표의 금액 검산값을 그대로 쓰지 않는다. 세부표 재탐색은 [별도 조건](validation.md)에 따른다.

## 3차에서 통합 또는 복구

[stage3.run](../experiments/segments/stage3.py)은 실행기에 `--stage3`를 지정했을 때 호출된다.

1. 2차 오류나 REVIEW가 있으면 [복구 경로](../experiments/segments/recover_stage3.py)로 보낸다. 결과 상태를 따로 확인한다.
2. 일반 통합 대상은 검산된 연결 SEGMENT 중 부모 금액이 있고 지원 통화이며, 종속기업·세부항목·기준 대조 근거가 있는 경우다. 통합할 행이나 대조표가 없으면 종료한다.
3. 모델이 세부 항목의 귀속·중복·매출 기준을 판단하고 [통합 검산](../experiments/segments/integration_check.py)이 금액 반영 여부를 결정한다. [비중 계산](../experiments/segments/composition.py)은 그 다음에 진행한다.

중단영업은 [공시 스캔](../experiments/segments/discontinued_scan.py)과 [근거 검토](../experiments/segments/discontinued_review.py)에서 먼저 확인한다. 기본 배치 v4에서는 원표 처리 후 전사 초과액이 남으면 [중단영업 검산](validation.md#기본-배치의-중단영업-검산)을 거쳐 별도 조정할 수 있다. 이 조정은 특정 사업부에 자동 배분하지 않으며 3차에서 다시 차감하지 않는다.
