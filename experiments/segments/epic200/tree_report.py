"""Post-hoc untagged recovery and offline report."""
from grade_tree import OUT,D,ROOT,load,estimate,c,relation,close,json
from tree50 import num

def rescue(r):
    xml=(ROOT.parents[1]/'data/legacy_input'/r['receipt']/(r['receipt']+'.xml')).read_text(encoding='utf-8-sig')
    scope,main,tabs,*_=c.locate(xml,'ifrs-full_Revenue')
    if scope!='consolidated':return []
    answers=[]
    for t in tabs.values():
        if not t.scale:continue
        for y,row in enumerate(t.grid):
            if y<2 or len(row)<4 or c.compact(t.cells[row[0]]) not in ('외부고객으로부터의수익','외부고객매출액','외부매출액'):continue
            if not all(len(a)==len(row) for a in t.grid[:y]):continue
            if c.compact(t.cells[t.grid[0][1]])!='당분기' or '합계' not in c.compact(t.cells[t.grid[1][-1]]):continue
            if len(set(row))!=len(row) or any(num(t.cells[k]) is None for k in row[1:]): continue
            entries=[(t.cells[t.grid[1][j]],int(num(t.cells[k])*t.scale),f'T{t.number}:{k}') for j,k in enumerate(row[1:],1)]
            if any(not a for a,_,_ in entries) or len({a for a,_,_ in entries})!=len(entries): continue
            if all(close(r['target'],v) for v in (entries[-1][1],sum(v for _,v,_ in entries[:-1]))): answers.append(entries[:-1])
    return answers[0] if len(answers)==1 else []

def report():
    a=load(OUT/'trees.json')
    ref=load(D/'checks.json')
    cost=sum(estimate(load(OUT/(x['code']+'.response.json'))['usage']) for x in a)
    rescued={}
    for x in a:
        if not x['valid']:
            z=rescue(x)
            if z and len(z)==len(x['unpaired']) and all(sum(bool(relation(n,b,'')) and close(amt,v) for b,amt in x['unpaired'])==1 for n,v,k in z):
                rescued[x['code']]=z
    (OUT/'recovered.json').write_text(json.dumps(rescued,ensure_ascii=False,indent=2),encoding='utf8')
    print(rescued)
    lines=['# 공시 기반 계층 추출 실험 · 2026년 1~9월','',
      '이전과 같은 코스피 200 중 50개사다. 에픽 FS-Q 3개 분기와 연결 기준액이 있는 고정 표본이다. 원본 XML과 공시 구조 인덱스로 후보를 만들고 회사당 한 번 GPT-6 Luna에 공시 발췌와 ID를 보냈다. 에픽은 사후 비교에만 사용했다.',
      f'비용은 캐시 사용 내역을 포함한 표준가 추정치 USD {cost}다. 금액 단위는 원이다.',
      '','|판정|이전 50개사|이번 50개사|','|---|---:|---:|']
    for title,prior,now in [('연결 누적 합계 0.1% 이내','balanced','balanced'),('이름 없이 금액 정렬 후 전 행 근접','amounts_only','amounts'),('동의어·약칭 허용 전 행 근접','old_semantic','passed')]:
        lines.append(f"|{title}|{sum(bool(x[prior]) for x in (a if prior=='old_semantic' else ref))}|{sum(bool(x[now]) for x in a)}|")
    lines+=['','모델이 고른 ID와 공시 원문 셀을 재대조했다. 연결 검산은 최상위 합산액에 조정액을 반영한다. 에픽은 원문명을 유지하면서 목록 기호와 공백을 정리하고 기존 약칭·동의어 규칙으로 일대일 대응한 뒤 각 행이 0.1% 이내여야 통과한다. 표 선택, 추론 설정, 이름 처리도 바뀌어 개선 폭 전체를 한 요인에 귀속할 수 없다.',
        '','하위 항목은 원문에 이름이 등장하는 후보이며 부모·자식 관계를 전수 검증하지 않았다. 하위 금액은 셀의 명칭이 대응하고 병합·중복이 없는 경우에만 표시한다. 각 단계 금액은 서로 합산하지 않는다.',
        '','## 보류 건의 추가 검산','']
    for code,z in rescued.items():
        lines.append(f"{code}의 태그 없는 외부고객 수익 행에서 원문 합계와 연결 기준액, 에픽 전 행을 확인했다. 본 실험 성적에는 포함하지 않았다.")
        lines.extend(f'- {n} {v:,}원 ({k})' for n,v,k in z)
    lines+=['','[추출 결과](trees.json) · [보류 복구](recovered.json) · [입력 목록](sample.json)','',
      '|기업|에픽|연결|금액만|하위 후보 수|3단계 후보 수|','|---|---|---|---|---:|---:|']
    for x in a:
        ks=[k for z in x['roots'] for k in z['children']]
        lines.append(f"|[{x['name']}]({x['code']}.input.json)|{x['status']}|{'통과' if x['balanced'] else '미통과'}|{'통과' if x['amounts'] else '미통과'}|{len(ks)}|{sum(len(k['products']) for k in ks)}|")
    def won(v):return f'{v:,}' if v is not None else '—'
    for x in a:
        n=x['receipt']
        lines+=['',f"## {x['name']} {x['code']}",f"[XML 원문](../../../../../../data/legacy_input/{n}/{n}.xml) · 추출 {won(x['net'])} / 연결 {won(x['target'])} · {x['basis']} · 조정 {', '.join(x['adjustment']) or '없음'}",'']
        for z in x['roots']:
            lines.append(f"- **{z['name']}** {won(z['krw'])} ({z['cell']}) · 에픽 {z.get('epic','미대응')} {won(z.get('reference'))} {z.get('check','')}")
            for k in z['children']:
                lines.append(f"  - {k['name']} {won(k['krw'])} {k['cell'] or ''}")
                lines.extend(f'    - {v}' for v in k['products'])
        if x['unpaired']: lines+=['','미대응 에픽 항목은 '+', '.join(f'{b} {won(v)}' for b,v in x['unpaired'])+'이다.']
    (OUT/'report.md').write_text('\n'.join(lines),encoding='utf8')
if __name__=='__main__':report()
