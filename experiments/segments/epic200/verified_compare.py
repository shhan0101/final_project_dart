"""Offline paired evaluation. Never feed reference matches back into ranking."""
from verified_tables import DEST,load
from score_repeat import read_refs,loadset,check
from contextlib import closing
from collections import Counter
import sqlite3,json
from pathlib import Path
BASE=DEST.parent/'tree50_repeat01'

def evaluate():
    old,new=loadset(BASE),loadset(DEST)
    assert len(old)==50 and old.keys()==new.keys()
    rows=[]
    with closing(sqlite3.connect((BASE.parent/'reconcile.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        for x in load(DEST/'classified.json'):
            code=x['code']
            before,after=old[code],new[code]
            assert (before['target'],before['receipt'])==(after['target'],after['receipt'])
            refs=read_refs(db,code)
            options=[dict(table=p['table'],kind=p['kind'],**check({**after,**p},refs,BASE)) for p in x['plans']]
            rows.append(dict(code=code,name=x['name'],old=check(before,refs,BASE),new=check(after,refs,BASE),refs=refs,options=options))
    assert len(rows)==len(set(x['code'] for x in rows))==50
    (DEST/'comparison.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf8')
    return rows

def report(rows):
    current=loadset(DEST)
    notes=Path(__file__).with_name('verified_notes.txt')
    notes=dict(s.split('|',1) for s in notes.read_text('utf8').splitlines() if s) if notes.exists() else {}
    lines=['# 공시 매출표 검산과 에픽 대조 · 2026년 1~9월','',
        '같은 50개사와 같은 접수번호를 비교했다. 에픽 FS-Q 원본에서 1~3분기를 재합산했다. 전 행 통과는 최상위 사업부가 명칭·동의어로 일대일 대응되고 각 금액이 공시 대비 0.1% 이내인 경우다. 금액만 비교할 때는 같은 행 수와 정렬한 금액을 확인한다. 검산은 연결조정을 포함한다. 하위 분류는 평가에서 제외했다.',
        '','|지표|직전 실행|이번 실행|','|---|---:|---:|']
    for k,title in [('balanced','연결 매출 검산'),('money','금액만 일치'),('passed','에픽 전 행 일치')]:
        lines.append('|'+title+'|'+'|'.join(str(sum(x[a][k] for x in rows)) for a in ['old','new'])+'|')
    for value in [True,False]:
        lines+=['',('신규 통과 ' if value else '통과 → 검토 ')+(', '.join(x['name'] for x in rows if x['new']['passed']==value!=x['old']['passed']) or '없음')]
    lines+=['','검토 메모의 단위는 백만원이다. T는 공시 XML 표 번호다. 기업명을 누르면 공시 원문과 셀 근거, 에픽 금액을 볼 수 있다. 대안은 사후 비교용으로만 표시한다. 금액 차이가 있으면 명칭 차이보다 먼저 표시한다.','','|기업|선택 표|에픽|금액만 일치|전 행 일치 대안|검토 메모|','|---|---|---|---|---|---|']
    counts=Counter()
    for x in rows:
        code=x['code'];z=current[code];s=x['new']
        cat='통과' if s['passed'] else '금액 차이 포함' if 'EPIC_AMOUNT' in s['tags'] else '명칭·분류'
        counts[cat]+=1
        alt=', '.join('T'+str(o['table']) for o in x['options'] if o['passed']) if not s['passed'] else ''
        lines.append(f"|[{x['name']}](filing_first/report.md#s{code})|T{z['table']}|{cat}|{'O' if s['money'] else 'X'}|{alt}|{notes.get(code,'')}|")
    print(counts,lines[5:13])
    (DEST/'comparison.md').write_text('\n'.join(lines),encoding='utf8')
if __name__=='__main__':report(evaluate())
