# DART 매출 추출 문서

**2026년 1~9월 누적 매출**을 공시 원문에서 추출해 회사별 사업부·제품 매출과 비중을 만든다. 두 추출 에이전트가 표와 셀을 고르고, Python이 원문 금액을 복원해 검산한다. 최종 통합은 `--stage3`로 실행한다.

[전체 흐름도](pipeline_full.md#overview) · [① 사업부 추출](pipeline_full.md#agent1) · [② 표 분류](pipeline_full.md#classification) · [② 세부매출 추출](detail_basis_plan.md) · [Python 최종 통합](pipeline_full.md#agent3)

## 현재 처리 방식

- **사업부 추출** — Python이 전사매출과 중단영업 매출을 확인한다. XBRL 검산이 통과하면 ①의 표 선택을 생략한다.
- **세부 사업 추출 · 기본 B 구조** — ②가 표 유형을 분류한다. `SEGMENT`일 때 사업부별로 표와 셀을 선택한다. Python이 귀속을 대조하고, 불명확한 행만 별도 LLM이 판단한다. 이때 필요하면 MCP로 3·4절 전문을 함께 요청한다.
- **최종 통합** — 세부행을 채택하지 못하면 검산된 상위 사업부를 유지한다. Python이 조정행을 한 번만 반영하고 전사합과 비중을 검산한다. 제품의 사업부 귀속 확인과 향후 테마 분류는 별개다.

## 목적별 안내

| 확인할 내용 | 문서 |
|---|---|
| 실행 준비, 옵션, 저장 위치 | [실행 안내](pipeline.md) |
| XBRL 직행, 표 유형별 처리, 최종 통합 | [매출 추출 요약](extraction.md) |
| 단계별 흐름도, 분기와 코드 근거 | [전체 상세 가이드](pipeline_full.md) |
| 후보표 12개, 귀속 확인, MCP, 재탐색 | [세부매출 추출](detail_basis_plan.md) |
| 허용 오차, 기타 30%, 중단영업, 비중 분모 | [검산과 비중](validation.md) |
| 7개사 23개 사업부 비교, 캐시 비용, 과거 ETF 배치 | [결과와 비용](results.md) |
| 정확도 점검, 미해결 문제, 보류한 최적화 | [한계와 개선사항](limitations.md) |

## 필요한 자료만 찾기

- **기업 사례** — [삼성전자 원문 안내](examples/samsung_dart_tags.md), [XBRL 발췌](examples/xbrl_example/README.md), [CJ 세부매출](examples/cj-subsegment-results.md), [CJ 누락 분석](examples/segment-cj-trace.md). 과거 사례는 당시 실행 기준이다.
- **데이터베이스** — [팀 가이드](database/supabase_team/TEAM.md)와 [설정 안내](database/supabase_team/README.md). 원래 배포한 ZIP은 [database/](database/)에 보관했다.
- **평가 전용** — [evaluation/](evaluation/)에 전사매출 비교, 오차 사례, 표 선택 평가를 모았다. 평가 자료는 [고정 절차](../AGENTS.md)를 거친 뒤에만 연다.
- **그림** — [assets/](assets/)의 도식은 당시 설계를 나타낸다. 현재 분기는 [파이프라인](pipeline.md)을 따른다.

## 과거 기록

[33개사](archive/experiment_33/) · [50개사](archive/experiment_50/) · [828개사](archive/experiment_828/) · [이전 설계](archive/old_design/) · [이전 계획](archive/old_plans/) · [팀 배포 ZIP 보관 위치](archive/)

이전 기록에는 평가 내용이 섞여 있을 수 있다. 문서 경로와 무관하게 한경에서 유래한 정보는 평가 전용이다. 사례·문서·평가 결과를 추출 프롬프트나 검색 인덱스로 사용하지 않는다.
