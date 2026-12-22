# 문서 목차

[전체 흐름도](pipeline_full.md#overview) · [① 사업부 추출](pipeline_full.md#agent1) · [② 세부 사업 추출](pipeline_full.md#agent2) · [③ 최종 통합](pipeline_full.md#agent3) · [공통 중단영업 검산](pipeline_full.md#stop) · [708개사 별도 차감 효과](pipeline_full.md#stop-effect)

실행 명령만 필요할 때는 1번부터 읽는다. 숫자가 예상과 다르면 3번에서 검산 기준을 확인하고 4번에서 집계 대상을 확인한다.

| 순서 | 문서 | 확인할 내용 |
|---|---|---|
| 1 | [파이프라인](pipeline.md) | 필요한 입력, 실행 옵션, 결과 위치 |
| 2 | [매출 추출](extraction.md) | XBRL 직행과 1차 경유, 2차 분류, 3차 통합 |
| 3 | [검산과 비중](validation.md) | 허용 오차, 기타 30%, 조정액과 분모 |
| 4 | [결과와 비용](results.md) | 765·708·728개사 구분, 비용 집계 |
| 5 | [한계와 개선사항](limitations.md) | 구현 완료, 미해결, 보류 |

## 필요한 자료만 찾기

- **기업 사례** — [삼성전자 원문 안내](examples/samsung_dart_tags.md), [XBRL 발췌](examples/xbrl_example/README.md), [CJ 세부매출](examples/cj-subsegment-results.md), [CJ 누락 분석](examples/segment-cj-trace.md). 과거 사례는 당시 실행 기준이다.
- **데이터베이스** — [팀 가이드](database/supabase_team/TEAM.md)와 [설정 안내](database/supabase_team/README.md). 원래 배포한 ZIP은 [database/](database/)에 보관했다.
- **평가 전용** — [evaluation/](evaluation/)에 전사매출 비교, 오차 사례, 표 선택 평가를 모았다. 평가 자료는 [고정 절차](../AGENTS.md)를 거친 뒤에만 연다.
- **그림** — [assets/](assets/)의 도식은 당시 설계를 나타낸다. 현재 분기는 [파이프라인](pipeline.md)을 따른다.

## 과거 기록

[33개사](archive/experiment_33/) · [50개사](archive/experiment_50/) · [828개사](archive/experiment_828/) · [이전 설계](archive/old_design/) · [이전 계획](archive/old_plans/) · [팀 배포 ZIP 보관 위치](archive/)

이전 기록에는 평가 내용이 섞여 있을 수 있다. 문서 경로와 무관하게 한경에서 유래한 정보는 평가 전용이다. 사례·문서·평가 결과를 추출 프롬프트나 검색 인덱스로 사용하지 않는다.
