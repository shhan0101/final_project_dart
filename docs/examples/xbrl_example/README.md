# XBRL 태그 예시: 삼성전자 2026년 3분기보고서

원본: `data/dart_xml_20261212/main/005930/20261116001482.xml` (접수번호 20261116001482). 아래 두 파일은 원본에서 표 부분을 잘라내기만 했습니다. 내용은 바꾸지 않았습니다.

| 파일 | 내용 |
|---|---|
| `삼성전자_연결손익계산서_원문.xml` | 연결 손익계산서 전체. 원본 4512~4718행 |
| `삼성전자_부문별매출_원문.xml` | 영업부문(DX·DS·SDC·Harman) 매출 표. 원본 21724~21874행 |

## 칸 하나의 구조

```xml
<TE ACODE="ifrs-full_Revenue"
    ACONTEXT="CFY2026dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember"
    ADECIMAL="-6" ANEGATED="N">500,626,123</TE>
```

| 속성 | 뜻 | 이 문서에서 쓰인 칸 수 |
|---|---|---:|
| `ACODE` | 계정 이름표. 이 칸이 무슨 항목인지 | 5,552 |
| `ACONTEXT` | 기간과 기준(연결/별도, 부문 등) | 3,943 |
| `ADECIMAL` | 단위. `-6`이면 백만 원 | 3,558 |
| `ANEGATED` | 음수 표시 여부 | 3,558 |
| `AUNIT` | 통화·주식 수 같은 단위 이름 | 103 |

문서 전체에서 이름표가 붙은 칸은 5,552개이고, 서로 다른 계정 코드는 709종입니다.

## ACODE 앞부분(접두어)의 종류

| 접두어 | 뜻 | 예 | 칸 수 |
|---|---|---|---:|
| `ifrs-full_` | 국제회계기준(IFRS) 표준 계정 | `ifrs-full_Revenue` 매출액, `ifrs-full_CostOfSales` 매출원가 | 3,350 |
| `dart_` | 금융감독원(DART)이 추가로 정한 한국 계정 | `dart_OperatingIncomeLoss` 영업이익 | 883 |
| `entity00126380_` | 회사가 직접 만든 계정 (00126380 = 삼성전자 고유번호) | 회사 고유 항목 | 634 |
| 그 밖 (`SH5`, `BSS`, `SIGN` 등) | 재무제표 밖의 서식 항목 (주주, 서명, 공시 서식 등) | — | 685 |

## ACONTEXT 읽는 법

`CFY2026dTQA_…_ConsolidatedMember`는 밑줄로 나뉜 조각을 차례로 읽습니다.

| 조각 | 뜻 |
|---|---|
| `CFY` / `PFY` / `BPFY` | 당기 / 전기 / 전전기 |
| `2026` | 회계연도 |
| `d` / `e` | 기간 값(손익처럼 쌓이는 값) / 시점 값(재무상태표처럼 그날의 값) |
| `TQ` | 3분기 |
| `A` / `Q` | 누적 / 3개월 |
| `…Axis_…Member` | 축과 그 값. 예: 연결·별도 축의 연결 값 |

이 문서에서 많이 쓰인 축:

| 축 | 뜻 |
|---|---|
| `ConsolidatedAndSeparateFinancialStatementsAxis` | 연결인지 별도인지 |
| `SegmentsAxis` | 어느 영업부문인지 (예: `DxSegmentsMember`) |
| `SegmentConsolidationItemsAxis` | 부문 금액인지, 내부거래 제거·조정인지 |
| `ProductsAndServicesAxis` | 어느 제품군인지 (예: `SmartphoneEtcMember`) |
| `GeographicalAreasAxis` | 어느 지역인지 |

## 부문 매출 칸 예시 (DX 부문, 2026년 3분기 누적)

```xml
<TE ACODE="ifrs-full_Revenue"
    ACONTEXT="CFY2026dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember
              _ifrs-full_SegmentConsolidationItemsAxis_ifrs-full_OperatingSegmentsMember
              _ifrs-full_SegmentsAxis_entity00126380_DxSegmentsMemberOf…"
    ADECIMAL="-6">152,731,608</TE>
```

ACONTEXT는 원래 한 줄인데, 읽기 쉽게 세 줄로 나눴습니다. 이 칸의 금액 152,731,608백만 원은 약 1,527,316억 원입니다. 발표 자료의 DX 부문 매출과 같은 값입니다.

삼성전자는 부문 매출에도 이름표를 붙였지만, 모든 회사가 그러지는 않습니다. 기업 전체 매출에는 95.7%의 기업에 태그가 있었던 반면, 사업부별·제품별 매출에는 태그가 없는 경우가 많습니다.
