"""Compare route availability, never feed old classifications into the two nodes."""
from report_review50 import KEY, ROOT, DOC, read_frozen, rows, md
from collections import Counter
import sys


def compare(version):
    if version!='d469a5bebaba042c592060c35b95f28b0b9969b240e9e314d68e25cd90dd6c1b':
        raise ValueError('This report describes the pinned offline run only')
    base=ROOT/'results/review_basis'/version
    new=read_frozen(base)
    old=read_frozen(ROOT/'results/theme_sealed'/KEY)
    index={r['c']:r for r in new['companies']}
    assert len(index)==828 and not new['live']
    summary=Counter()
    table=[]
    for d in old['companies']:
        r=index[d['c']]
        assert d.get('filing_sha')==r['sha']
        ctx=r.get('ctx',{})
        status={'SegmentsAxis':'사업부','ProductsAndServicesAxis':'제품 직속'}.get(ctx.get('axis'),r['reason'])
        summary[status]+=1
        if r.get('verified_details'):
            summary['분해']+=1
        if r.get('links'):
            summary['관계']+=1
        labels=' / '.join(dict.fromkeys(f['label'] for f in r.get('links',[])))
        themes=' / '.join(dict.fromkeys(f['t'] for f in rows(d)))
        table.append(f"| {d['name']} | {len(rows(d))} | {themes} | {status} | {r['selected'] or '—'} | {md(labels) or '—'} |")
    print(summary)
    body=f"""# 새 표 선정·제품 귀속 노드와 기존 50개사 비교

[기존 50개사 상세 분류](run-review-50-analysis.md) · [828개사 노드 결과](../experiments/segments/results/review_basis/{version}/routing.csv) · [고정 원본](../experiments/segments/results/review_basis/{version}/frozen.json)

기존 50개사에서 테마를 다시 추론하지 않았다. 아래 대표 테마는 기존 고정본의 값이다. 새 단계는 실제 DART 원문과 검산 결과로 별도 실행하고 마지막에 종목코드와 원문 해시를 대조했다. 한경 평가 자료와 이전 분류 결과는 두 노드에 입력하지 않았다.

## 50개사에 적용하면

```text
기존 표본 50
 ├─ 19  새 경로에서 표 선택
 │   ├─ 16  사업부 표
 │   └─  3  제품 표를 전사 직속으로 사용
 └─ 31  보류
     ├─ 18  조건을 충족한 후보 없음
     ├─ 10  복수 구성 또는 검산 재검토
     ├─  2  다른 셀에서 같은 명칭 반복
     └─  1  본문 없음
```

CJ·호텔신라·OCI홀딩스에서 6개 제품 설명 관계를 찾았다. 이 50개사에서는 새 두 노드만으로 부모액을 세부 매출로 교체한 사례가 없다. 기존 탐색으로 분해한 일진전기의 전선은 새 기준표에서 상위 행으로 유지됐다. 혜인은 다른 셀에 같은 명칭이 반복돼 표 선택을 보류했다. 기존의 세부 탐색을 유지하고 미선정 기업은 별도 탐색하는 편이 안전하다. 두 실행의 기업 수 차이를 분류 정확도 차이로 읽을 수 없다.

## 828개사 실행 결과

통과 후보가 한 축 이상 있었던 522개사 중 349개사에서 표를 자동 선택했다. 사업부 291개사(XBRL 186, 일반 XML 105), 사업부 없이 제품 직속 58개사(XBRL 19, 일반 XML 39)다. 나머지 479개사는 미선정이다. 145개사는 복수 구성·검산 재검토, 10개사는 명칭 중복, 255개사는 적합 후보 없음, 36개사는 전사액 미확보, 32개사는 본문 없음, 1개사는 해시 불일치다.

43개사에서 211건의 관계를 기록했다. 이 중 91건은 같은 금액 셀의 설명이며 120건은 명시적인 상위 머리글 연결이다. 같은 제품이 여러 표에 반복될 수 있어 독립 제품 수로 읽으면 안 된다. 남성 1개, 녹십자 1개, 일성건설 2개, 삼성출판사 1개로 총 5개 부모를 16개 세부행으로 분해했다. 이들 4개사는 기존 50개사와 겹치지 않는다.

## 작동 방식

1. [select_basis](../experiments/segments/review_basis.py)는 고정한 두 입력의 해시를 검사하고 표·셀·라벨·단위·금액을 원문에서 복원한다. 검증된 사업부를 먼저 쓰고 없으면 제품 직속 경로를 사용한다. 같은 축은 XBRL 우선이다. 같은 구성은 묶고 상하위 관계가 입증되면 상위표를 선택한다. 애매하면 보류한다.
2. [link_products](../experiments/segments/review_basis.py)는 같은 금액 셀이면 설명만 기록한다. 같은 기준에서 상위 머리글이 명시되고 두 개 이상 세부액 합이 반올림 범위와 5% 미만 기준을 모두 충족해야 분해한다. 조정액은 임의 배분하지 않는다.
3. [run_review](../experiments/segments/run_review.py)는 고정한 입력에서 검증된 세부행을 found로 넘긴다. 기존 classify가 이를 지우지 않으며 나머지 모호한 행에는 기존 탐색을 적용한다. [최종 장부](../experiments/segments/review_roles.py)는 선택한 기준표의 전사액과 조정액을 사용한다.

## 재현

저장소 루트에서 아래 명령은 외부 모델을 호출하지 않는다. 표본과 신규 고정본의 비교는 별도 프로세스에서 실행한다.

```powershell
Set-Location experiments/segments
.venv/Scripts/python.exe -B -X utf8 run_review.py --basis-only
.venv/Scripts/python.exe -B -X utf8 report_basis50.py {version}
```

기본 run_review 실행은 기존 50개사 방식을 유지한다. `--basis-only --live`는 애매한 표와 관계의 근거를 모델에 요청할 수 있어 비용이 발생한다. `--basis-run <고정본 SHA-256>`은 기존 50개사 중 선택된 기업만 후속 분류에 연결한다. 별도 응답 캐시가 없으면 이 경로의 실제 분류에도 `--live`가 필요하다. 이번에는 실제 모델을 호출하지 않았다. 기존 분류 모듈에 남은 50개사 전역 입력 의존성 때문에 전체 828개사 후속 테마 분류는 별도 작업이다.

## 기업별 대조

| 회사 | 기존 최종 행 | 기존 대표 테마 | 새 입력 상태 | 후보 ID | 신규 관계의 제품명 |
|---|---:|---|---|---|---|
"""
    (DOC/'run-review-basis-results.md').write_text(body+'\n'.join(table)+'\n',encoding='utf8')


if __name__=='__main__':
    compare(sys.argv[1])
