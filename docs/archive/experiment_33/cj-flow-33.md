# CJ 방식 33개사 검토

[검토 페이지](http://127.0.0.1:18743/#001040) · [추출 실행](../../../experiments/segments/run_pipeline33.py) · [고정 결과](../../../experiments/segments/results/all_table_candidates/pipeline33/cj_flow_v1/config-2b7ba3607fbd56fbc632d30f250e3ae4a85fd4dc545998133169d68f3151ed65/frozen-d30e41eb65442474a21bd40278c733251d28025bd3016c5d98d41ebd1ea75ea4.json)

2026년 1~9월 누적, 기존 30개사와 CJ·삼성전자·SK하이닉스를 합친 개발 표본이다. 신규 표본의 정확도로 해석하지 않는다.

## 실행과 평가

1. 공시 원문으로 후보를 재구성하고 1차 선택·확인·재선택을 수행한다. 일반 재선택 최대 2회, 1차 최대 7회다.
2. 1차 선택표를 분류한다. 제품 또는 사업부와 제품이 함께 있으면 원표를 유지한다. OTHER는 최대 2회 재선택·재분류한다.
3. SEGMENT는 사업부 좌표 복원과 전사 검산 후 내부·외부매출을 찾는다. 대조표와 순매출 후보가 있으면 근거 선택과 교차 검산을 추가한다. 확보한 기준액으로 제품표를 검색하고 원표 기준으로 세부액을 검산한다. 법인별 매출표는 별도 참고 내역으로 분리한다. 법인 매출과 그룹 매출은 중복될 수 있다.
4. 결과를 해시로 고정한 뒤에만 검토 서버가 한경 FS-Q의 3개 분기를 합산한다. 채점은 평가 폴더의 ratings.json에 저장한다. 한경과 채점 정보는 추출에 전달하지 않는다.

## 실제 경로

| 1차 표 분류 | 기업 수 | 2차 결과 |
|---|---:|---|
| SEGMENT | 15 | 8개사에서 하위 항목을 하나 이상 확보. 내부·외부매출 분리 검산은 CJ 1개사 |
| PRODUCT | 14 | 원표 유지 |
| SEGMENT_PRODUCT | 2 | 원표 유지 |
| OTHER | 2 | 에이테크솔루션은 PRODUCT, 엠로는 OTHER 유지 |

1차 성공·2차 성공·한경보다 상세 여부는 독립적으로 판정한다. 각 지표의 분모는 해당 질문에 응답한 기업 수다. 기업별 완료는 세 항목을 모두 표시했을 때 집계한다. 키보드 1과 2로 단계를 바꾸고 좌우 방향키로 기업을 이동한다.

## 재현

작업 위치는 `experiments/segments`다. 첫 줄은 저장된 1차 결과와 모델 응답으로 2차를 오프라인 재현한다. 둘째 줄은 이 실행의 검토 서버를 다시 열 때 사용한다.

```powershell
.venv/Scripts/python.exe -B -X utf8 run_pipeline33.py cj_flow_v1
.venv/Scripts/python.exe -B -X utf8 review_pipeline33.py results/all_table_candidates/pipeline33/cj_flow_v1/config-2b7ba3607fbd56fbc632d30f250e3ae4a85fd4dc545998133169d68f3151ed65/frozen-d30e41eb65442474a21bd40278c733251d28025bd3016c5d98d41ebd1ea75ea4.json
```

새로 유료 호출을 실행할 때는 `run_pipeline33.py`에 사용하지 않은 실행 ID와 `--live`를 지정한다. 같은 실행 ID에서는 같은 요청 키의 응답을 재사용한다.
