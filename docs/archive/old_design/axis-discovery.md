# DART 본문 XBRL 축 전수조사와 사업부 표 선정

2026년 3분기 누적 기준 828개사. [1차 사업부·조정](../../../experiments/segments/results/review_basis/44b9fb6829dbd0fda769070af65fcdc4cbb24db6ade8b79621848ebba67762d7/stage1.csv) · [2차 사업부 안의 세부매출](../../../experiments/segments/results/review_basis/44b9fb6829dbd0fda769070af65fcdc4cbb24db6ade8b79621848ebba67762d7/stage2.csv) · [회사별 선정·보류](../../../experiments/segments/results/review_basis/44b9fb6829dbd0fda769070af65fcdc4cbb24db6ade8b79621848ebba67762d7/routing.csv) · [표준 축 없는 433개사](../../../experiments/segments/results/review_basis/44b9fb6829dbd0fda769070af65fcdc4cbb24db6ade8b79621848ebba67762d7/missing433.csv)

## 예전 DartLab 경로에서 왜 빠졌나

[조사 기록](../../../experiments/segments/research/dartlab/README.md)과 [가져온 함수](../../../experiments/segments/dartlab_rules.py#L1)를 보면 저장소는 DartLab 0.12.0의 일부 함수를 사용했다. 표를 후보에 올리고 검산하는 조건은 이 프로젝트가 별도로 정했다. [기존 후보 생성](../../../experiments/segments/collect.py#L238)은 이미 SegmentConsolidationItemsAxis를 처리했다. [계정 수집](../../../experiments/segments/audit30.py#L46)과 [선택](../../../experiments/segments/collect.py#L327)에는 notes.zip의 당기 연결 원화 매출·이자 계정 대조도 있었다. 회사가 자체 정의한 계정은 이 단계에서도 빠질 수 있다.

아래는 예전 표 파싱·tagged·verify 함수를 현재 보관 중인 원문 세 표에 적용한 결과다. 당시 전체 실행이나 DartLab 패키지 자체를 재현한 범위까지는 아니다. 세 회사 모두 이번 1차 결과에 들어갔다.

| 원문 | 예전 함수가 멈춘 지점 | 이번에 읽은 근거 |
|---|---|---|
| [SGC에너지 T134](../../../data/dart_xml_20261212/main/005090/20261113000527.xml#L7609) | 5행 첫 칸은 ‘수익 및 성과’, 둘째 칸이 ‘수익’이다. 첫 칸의 짧은 매출 문구만 검사해 후보 0개 | 금액 셀의 매출 계정과 부문 멤버 |
| [AK홀딩스 T251](../../../data/dart_xml_20261212/main/006840/20261116001765.xml#L13548) | 사업부가 세로로 나열되고 금액은 6열에 있다. 한 행에서 여러 부문 금액을 찾으니 후보 0개 | 같은 계정·축의 셀을 행 경계와 무관하게 묶음 |
| [일진전기 T99](../../../data/dart_xml_20261212/main/103590/20261111000194.xml#L7295) | 회사 정의 부문 2개만 잡고 표준 AllOtherSegmentsMember를 누락해 1,892,596천 원 부족 | 전선·전력시스템과 공시된 기타부문까지 합산 |

## 어디까지 찾았나

```text
828개사 ── 본문 없음 32 / 해시 불일치 1
  └─ 검증된 본문 795개사 → 축 558종 목록화
      ├─ 표준 SegmentsAxis 있음 362 → 1차 선정 219
      └─ 표준 SegmentsAxis 없음 433 → 1차 선정 107
                                      ├─ 다른 XBRL 축 24
                                      └─ 일반 XML 표 83
1차 선정 326개사 → 사업부별로 세부항목 대조 → 7개사 9개 사업부의 27개 항목
```

[축별 통계](../../../experiments/segments/results/filing_axes/2b68a1be798147eceed740e89788028a03b3271a22cdc995d289110be8a564b8/axes.csv) · [회사별 축 17,701행](../../../experiments/segments/results/filing_axes/2b68a1be798147eceed740e89788028a03b3271a22cdc995d289110be8a564b8/companies.csv) · [멤버 전체와 원문 식별자](../../../experiments/segments/results/filing_axes/2b68a1be798147eceed740e89788028a03b3271a22cdc995d289110be8a564b8/frozen.json)

[탐색기](../../../experiments/segments/discover_filing_axes.py)는 DART 본문 XML 안에서 금액 등에 붙은 ACONTEXT를 읽는다. 축은 금액을 나눈 기준이고 멤버는 그 기준의 개별 항목이다. 매출 계정으로 먼저 거르지 않고 2,702,166회 등장한 문맥을 수집했다. 공시별 중복을 제거해 합친 679,082개 문맥에서 파싱 실패는 0개였다. 별도 XBRL 패키지에만 있거나 이 본문에서 사용되지 않은 축까지 조사한 범위는 아니다.

표준 축 없는 433개사에서도 217종이 발견됐다. 그중 동일 범위·당기 누적의 표준 매출 계정 두 종류 중 하나가 찍힌 회사는 95개사다. 아래는 회사 중복을 허용한 집계다.

| 축 | 회사 수 | 해석할 때 주의할 점 |
|---|---:|---|
| GeographicalAreasAxis | 76 | 지역 |
| MajorCustomersAxis | 50 | 주요 고객 |
| TimingOfTransferOfGoodsOrServicesAxis | 49 | 수익 인식 시점 |
| SegmentConsolidationItemsAxis | 41 | 사업부와 연결조정이 섞일 수 있음 |
| CarryingAmount…GrossCarryingAmountAxis | 38 | 장부금액 관련 축 |
| ProductsAndServicesAxis | 37 | 제품·서비스 |
| PerformanceObligationsAxis | 8 | 수행의무 |
| CounterpartiesAxis | 2 | 거래상대방 |
| ContinuingAndDiscontinuedOperationsAxis | 2 | 계속·중단영업 |
| TypesOfCustomersAxis | 2 | 고객 유형 |

예를 들어 빙그레는 [단일 사업부 설명](../../../data/dart_xml_20261212/main/005180/20261116000556.xml#L608)과 [두 제품군 표](../../../data/dart_xml_20261212/main/005180/20261116000556.xml#L3943)가 함께 있다. 제품군 합계가 맞아도 두 사업부로 세면 안 된다.

## 1차 사업부 선정 규칙

1. [선정 코드](../../../experiments/segments/review_basis.py)는 공시에서 구한 당기 누적 전사액과 연결·별도 범위를 기준으로 쓴다. 표준 사업부 축에서 검산 가능한 구성을 얻지 못하면 [대체 축 검사](../../../experiments/segments/segment_axis_rules.py)를 적용한다.
2. 같은 표·축·계정으로 금액을 묶는다. 연결 범위를 제외하고 축이 여러 개 붙은 셀, 중복 문맥, 제품·지역·고객 등은 대체 축 자동 선정에서 제외한다. 매출 계정이거나 지정한 수익 행 이름을 가진 회사 확장 계정이어야 한다.
3. 양수인 부문 멤버가 최소 두 개 있어야 한다. 이름에 OfOperatingSegmentsMember, OfReportableSegmentsMember 또는 사업부에 해당하는 경로가 있는지 확인하고 각 구성 셀의 위·왼쪽 표 머리글에서 영업부문·보고부문·사업부문을 확인한다.
4. 소계는 한 번 더 더하지 않는다. 중단영업 행이 있으면 계속영업 소계와 구성 합을 대조한다. 회사 확장 계정은 표 안의 합계도 대조한다. 대체 축 경로는 표시 단위의 반올림 범위만 허용한다.
5. [LG화학 T898](../../../data/dart_xml_20261212/main/051910/20261116000765.xml#L39937)은 총부문수익 42,894,265에서 부문간수익 975,622를 한 번 차감하면 전사 41,918,643백만원이다. 두 행의 부문 구성이 같고 각 행의 합계도 맞는다. 각 사업부 값은 조정 전 금액으로 남기고 내부거래는 별도 차감한다. 개별 사업부의 외부매출로 간주하면 안 된다.
6. 일반 XML 사업부 표와 함께 후보를 비교한다. 서로 다른 구성이 남아 결정하지 못하면 보류한다. [코오롱글로벌 T148](../../../data/dart_xml_20261212/main/003070/20261117000120.xml#L10469)처럼 계정명에 중단영업 포함이 명시된 경우에는 합계가 맞더라도 목적에 맞는 범위인지 재확인이 필요하다.

| 1차 선정 경로 | 이전 | 이번 | 이번 중 표준 축 없는 회사 |
|---|---:|---:|---:|
| 표준 XBRL | 196 | 196 | 0 |
| 대체 축 직접 합산 | 21 | 40 | 23 |
| 대체 축 총수익에서 내부거래 차감 | 0 | 1 | 1 |
| 일반 XML | 97 | 89 | 83 |
| 합계 | 314 | 326 | 107 |

[이전 실행](../../../experiments/segments/results/review_basis/445ca154f3a334f5007e1475e6a8d179ef1c483b034233f8109aa7d58385e6d8/routing.csv)에서 선정된 314개사는 모두 이번에도 선정됐다. 12개사가 새로 들어왔다. 기존 선정 회사의 표와 금액이 모두 동일하다는 의미는 아니다. 선정하지 못한 502개사는 사업부 미확보 312, 복수 구성·검산 재검토 120, 전사액 미확보 36, 본문 없음 32, 해시 불일치 1, 동일 명칭의 서로 다른 셀 1이다.

## 2차 세부매출과 결과 검증

1차 사업부 1,118행과 조정 169행을 분리했다. 2차에서는 선택한 사업부별로 세부항목 합계를 해당 사업부 매출과 비교한다. 전사 매출과 일치하는 제품 표만으로는 귀속을 결정하지 않는다. 7개사 외에는 세부 분해가 확인되지 않았으므로 0원으로 해석하면 안 된다.

[내보내기 검사](../../../experiments/segments/export_segment_stages.py)는 1차 전사액 차이 1% 미만, 2차 사업부액 차이 5% 미만과 원문 셀 중복 사용 여부를 확인한다. 이는 출력 시의 상한이다. 326개사는 자동 선정 건수이며 정확도 평가 결과가 아니다. LLM 호출과 한경 정답지 사용은 없었다. [실행 고정본](../../../experiments/segments/results/review_basis/44b9fb6829dbd0fda769070af65fcdc4cbb24db6ade8b79621848ebba67762d7/frozen.json) · [CSV 해시](../../../experiments/segments/results/review_basis/44b9fb6829dbd0fda769070af65fcdc4cbb24db6ade8b79621848ebba67762d7/exports.json) · [회귀 테스트](../../../experiments/segments/test_filing_axes.py)

### 재실행

experiments/segments에서 실행한다. 마지막 명령은 이번 결과를 내보낸다. 새 실행을 내보낼 때는 두 번째 명령이 출력한 디렉터리 이름으로 해시를 교체한다.

```powershell
.venv/Scripts/python.exe -B -X utf8 discover_filing_axes.py
.venv/Scripts/python.exe -B -X utf8 run_review.py --basis-only
.venv/Scripts/python.exe -B -X utf8 export_segment_stages.py 44b9fb6829dbd0fda769070af65fcdc4cbb24db6ade8b79621848ebba67762d7
```
