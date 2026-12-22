"""Rules only. Never choose an XML table or revenue basis by looking at Epic amounts."""
import csv
import re
import unicodedata
from collections import Counter, defaultdict
from html import escape
from pathlib import Path

import compare_epic as source
import epic_diagnosis as trial

OUT = source.root / 'rule_v2'
OLD = re.compile(r'\(\s*(?:구(?=[\s:：.])|舊|구명칭|종전|이전명칭)[\s:：.]+([^()]+)\)')
SUFFIX = re.compile(r'(?:사업부문|사업부|부문|사업)$')
EXTRA = {
    'SK하이닉스': {'NAND Flash': 'NAND'},
    'LG씨엔에스': {'Digital BusinessService (SI/SM)': 'Digital Business Service'},
    '한전기술': {'원자력분야': '원자력', '에너지신사업분야': '에너지신사업', '원자로분야': '원자로'},
    '현대모비스': {'A/S용 부품 사업부문': 'A/S'},
}
UNSAFE = {('한화에어로스페이스', '항공우주부문')}


def key(name: str) -> str:
    raw = unicodedata.normalize('NFKC', name).casefold()
    raw = re.sub(r'\s+|\(주\)|\(\*\d*\)', '', raw)
    return SUFFIX.sub('', raw).rstrip('.')


def tokens(name: str) -> tuple[str, set[str]]:
    name = unicodedata.normalize('NFKC', name)
    former = {key(x) for x in OLD.findall(name)}
    return key(OLD.sub('', name)), former - {'', '기타', '공통'}


def reason(company: str, dart: str, epic: str) -> str:
    if (company, dart) in UNSAFE:
        return ''
    if dart == epic:
        return '동일명'
    left, old_l = tokens(dart)
    right, old_r = tokens(epic)
    if left and left == right:
        return '표기 정규화'
    if left in old_r or right in old_l:
        return '구명칭'
    target = EXTRA.get(company, {}).get(dart, source.alias.get(company, {}).get(dart, dart))
    if company == 'CJ대한통운':
        target = dart  # 구명칭만으로 판단
    if company in ('삼성전기', '대한항공'):
        right = key(epic.split('(')[0])
    if right and key(target) == right:
        return '기업별 별칭'
    return ''


def pair(company: str, names: list[str], labels: list[str]) -> list[tuple[int | None,str]]:
    # One-to-one only. A rename can overlap a retained or split business.
    links = [[(j, why) for j, label in enumerate(labels)
              if (why := reason(company, name, label))] for name in names]
    counts = Counter(j for row in links for j, _ in row)
    result = []
    for name, row in zip(names, links):
        if len(row)==1 and counts[row[0][0]]==1:
            result.append(row[0])
        elif row or (company, name) in UNSAFE:
            result.append((None,'범위 검토'))
        else:
            result.append((None,'미대응'))
    return result


def corrected(rows: list[dict], target: int) -> tuple[str, list[int]]:
    orig = [int(r['amount_krw']) for r in rows]
    if not rows or not all(r['basis']=='including_intersegment' and r.get('period_ok')
                           and r.get('xml')==v for r,v in zip(rows,orig)):
        return '',orig
    for field, label in [('ext_check','외부매출 행'), ('net_check','부문별 제거 반영')]:
        values=[r.get(field) for r in rows]
        if any(v is None or not 0<=v<=old for v,old in zip(values,orig)):
            continue
        if values!=orig and abs(sum(values)-target)<=sum(int(r['scale']) for r in rows):
            return label,values
    return '',orig


def choose(group: list[dict], code: str) -> tuple[dict | None,str]:
    tables={t['k']:t for t in trial.data[code]['t']}
    def headers(u: dict) -> list[str]:
        return [key(x) for x in tables[u['table']]['g'][0]]
    def usable(u: dict) -> bool:
        if any(re.search(r'주요매출처|주요거래처|매출처별',x) for x in headers(u)):
            return False
        if any(re.search(r'㈜|\(주\)|주식회사',v) for v in u['names']):
            return False
        return True
    group=[u for u in group if usable(u)]
    if not group:
        return None,'후보 없음'
    def priority(u: dict) -> int:
        kind=u['kind']
        if kind.startswith('본문'):
            head=tables[u['table']]['g'][0]
            first=[trial.compact(r[0]) for r in tables[u['table']]['g'] if r]
            labels=[trial.compact(x) for x in u['names']]
            by_segment=trial.compact(head[0]) in ('사업부문','사업별','부문','구분') and set(labels)<=set(first)
            return (3 if '매출 및 수주' in kind else 4)+(0 if by_segment else 3)
        if '수익의 구분' in tables[u['table']]['p'][-50:] and kind.startswith('표구조'):
            return 5
        if '외부' in kind and not u['adjust']:
            return 0
        return 1 if kind.startswith('주석') else 2
    pool=[u for u in group if priority(u)==min(map(priority,group))]
    if len(pool)!=1:
        return None,'동순위 복수 후보'
    return pool[0],'단일 후보' if len(group)==1 else '우선순위 후보'


def export(filename: str, records: list[dict]) -> None:
    with (OUT/filename).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)


def run() -> tuple[list[dict],list[dict]]:
    raw=source.load()
    reports=source.read('rule_v2/base/filings.csv')
    assert len(raw)==len(reports)==200 and {a['code'] for a in reports}==set(raw)
    by=defaultdict(list)
    for t in source.read('rule_v2/base/segment_revenues.csv'):
        by[t['receipt']].append(t)
    summary=[]; details=[]
    for a in reports:
        c=a['code']; n=a['company']; receipt=a['receipt']
        meta={'종목코드':c,'기업':n,'접수번호':receipt}
        rows=by[receipt]
        source.verify(rows,receipt)
        assert all(r['xml']==int(r['amount_krw']) for r in rows)
        names=[r['segment'] for r in rows]
        base=[int(r['amount_krw']) for r in rows]
        change,values=corrected(rows,int(a['statement_krw'] or 0))
        basis=[change or r['basis'] for r in rows]
        cells=[r['cell_id'].split(':',1)[1] for r in rows]
        status='기존 추출' if rows else '미확정'
        selection=''; adjustment=None
        if not rows or names==['단일부문']:
            group=trial.candidates(meta)
            item,selection=choose(group,c)
            if item:
                status='세부 후보' if rows else '추가 후보'
                names=item['names'];values=item['values'];base=[None]*len(names)
                cells=[f"T{item['table']}:{ref}" for ref in item['refs']]
                basis=[item['kind']]*len(names)
                adjustment=item['adjust']
            elif rows:
                status='단일 유지'
        # Epic is used only after the DART-only selection above.
        ep=[t for t in source.parts(raw[c]) if not re.search('조정|제거|내부거래|중단영업', t[0]) and not t[0].startswith('(')]
        labels=[t[0] for t in ep]
        matched=pair(n,names,labels)
        used=set();comp=good=0
        for i,(j,how) in enumerate(matched):
            if j is not None:
                used.add(j)
            val=source.ytd(ep[j]) if j is not None else None
            mark=source.verdict(values[i],val)
            comp+=int(val is not None)
            good+=int(mark in ('일치','0.1% 이내'))
            details.append(dict(**meta,상태=status,공시명=names[i],에픽명=labels[j] if j is not None else '',
                         연결근거=how,기준=basis[i],원문위치=cells[i],기존원=base[i],규칙원=values[i],
                         에픽원=val,차액원=source.diff(values[i],val),금액판정=mark))
        assert len(used)==sum(j is not None for j,_ in matched)
        full=bool(names) and len(used)==len(names)==len(ep)
        name_result='전체 대응' if full else '일부 대응' if used else '대응 없음' if names and ep else '자료 부족'
        summary.append(dict(**meta,상태=status,선택=selection,기준변경=change,명칭판정=name_result,
                            공시행=len(names),에픽행=len(ep),명칭연결=len(used),금액비교=comp,근접=good,
                            전행근접=bool(full and good==len(names)),미연결에픽=' · '.join(v for j,v in enumerate(labels) if j not in used),
                            후보조정원=adjustment,기존사유=a['reason']))
    export('summary.csv',summary)
    export('matches.csv',details)
    return summary,details
def report(summary: list[dict], details: list[dict], destination=OUT) -> None:
    blocks=[]
    money=source.money
    for a in sorted(summary,key=lambda a:(a['종목코드']!='000120',not a['기준변경'],a['기업'])):
        code=a['종목코드']
        rows=[r for r in details if r['종목코드']==code]
        lines=[]
        for r in rows:
            vals=[r['공시명'],r['에픽명'] or '—',r['연결근거'],money(r['기존원']),money(r['규칙원']),
                  money(r['에픽원']),money(r['차액원']),r['금액판정'],r['기준'],r['원문위치']]
            if '비교메모' in r:
                vals.extend([r['비교메모'],money(r['참고금액원']),money(r['내부매출원']),money(r['외부매출원']),money(r['부문조정원'])])
            lines.append('<tr>'+''.join('<td>'+escape(v)+'</td>' for v in vals)+'</tr>')
        label='전 행 근접' if a['전행근접'] else '차이 있음' if a['금액비교']>a['근접'] else '일부 근접' if a['근접'] else '비교 보류'
        text=a['기준변경'] or a['선택'] or a['기존사유']
        if '분모원' in a:
            text+=' · '+a['기준']+' · 부문합계 '+money(a['분모원'])+'백만원'
            if a['정부보조금원']:
                text+=' · 총액에 포함된 정부보조금 '+money(a['정부보조금원'])+'백만원'
        if a['후보조정원']:
            text+=' · 후보 전체 조정액 '+money(a['후보조정원'])+'백만원'
        blocks.append(f"""<details data-name="{a['명칭판정']}" data-label="{label}" data-status="{a['상태']}" {'open' if code=='000120' else ''}>
        <summary><b>{escape(a['기업'])}　{code}</b><span>{a['상태']}</span><span>{a['명칭판정']} · {a['명칭연결']}/{a['공시행']}</span><span>{label} · {a['근접']}/{a['금액비교']}</span></summary>
        <article>{escape(text)}　<a href="../../../../../data/legacy_input/{a['접수번호']}/{a['접수번호']}.xml">DART XML</a>　<a href="../../epic_excel/{code}.xlsx">에픽 엑셀</a>
        <div><table><thead><tr><th>공시명</th><th>에픽명</th><th>명칭 연결</th><th>기존</th><th>규칙 적용</th><th>에픽</th><th>차이</th><th>금액</th><th>기준</th><th>원문 위치</th></tr></thead><tbody>{''.join(lines)}</tbody></table></div>
        에픽 미연결　{escape(a['미연결에픽']) or '—'}</article></details>""")
    header="""<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>2026.09 종목별 검산</title>
    <style>body{width:94%;max-width:1450px;margin:32px auto;background:#f2f5f8;color:#173549;font:15px/1.65 Malgun Gothic,sans-serif}details{background:white;border-bottom:1px solid #dde6ed}summary{cursor:pointer;display:flex;flex-wrap:wrap;padding:14px}summary>*{flex:1;min-width:170px}summary b:before{content:'+　'}details[open] b:before{content:'−　'}article{padding:14px}div{overflow:auto}table{width:100%;white-space:nowrap;text-align:right;border-collapse:collapse;font-size:13px;margin:12px 0}td,th{padding:9px;border-bottom:1px solid #e8edf1}th{background:#e6eef3}td:nth-child(-n+3){text-align:left}td:nth-child(3),a{color:#007165}td:nth-child(5){font-weight:bold}nav{background:#143850;padding:13px;position:sticky;top:0;color:white}input,select{padding:6px;font:inherit;margin:3px;border:0}</style>
    <h1>사업부 명칭과 매출 검산 · 2026.09</h1>
    <p>코스피200　1~9월 누적 · 백만원　<a href="summary.csv">기업별 CSV</a>　<a href="matches.csv">사업부별 원 단위 CSV</a></p>
    <p>명칭은 연결 행 / 공시 행, 금액은 0.1% 이내 행 / 비교 가능 행입니다. 전 행 근접은 양쪽 후보가 모두 일대일 대응한 경우입니다. 두 출처의 내부거래 기준은 다를 수 있습니다. 추가·세부 후보는 검토용이며 기존 단일부문과 더하지 않습니다.</p>
    <nav><input id="q" placeholder="종목·사업부·구명칭 검색"><select id="name"><option value="">명칭 전체</option><option>전체 대응</option><option>일부 대응</option><option>대응 없음</option><option>자료 부족</option></select><select id="label"><option value="">금액 전체</option><option>전 행 근접</option><option>차이 있음</option><option>일부 근접</option><option>비교 보류</option></select><select id="status"><option value="">출처 전체</option><option>기존 추출</option><option>단일 유지</option><option>추가 후보</option><option>세부 후보</option><option>미확정</option></select> <b id="count"></b></nav>"""
    footer="""<script>const e=id=>document.getElementById(id);function show(){let n=0;for(let d of document.querySelectorAll('details')){d.hidden=['name','label','status'].some(k=>e(k).value&&e(k).value!==d.dataset[k])||!d.textContent.toLowerCase().includes(e('q').value.trim().toLowerCase());if(!d.hidden)n++}e('count').textContent=n+'개사'}document.addEventListener('input',show);show()</script></html>"""
    content=''.join(blocks)
    if summary and '분모원' in summary[0]:
        content=content.replace('<th>원문 위치</th>','<th>원문 위치</th><th>비교 메모</th><th>참고 금액</th><th>내부</th><th>외부</th><th>부문 조정</th>')
        header=header.replace('<nav>', '<p>조정 전 총매출(GROSS) 우선 · UNKNOWN은 제거 여부 미확인 · REVIEW는 검산 보류. 참고 금액은 비교용으로만 표시합니다. <a href="products.csv">하위 제품 CSV</a></p><nav>')
    (destination/'index.html').write_text(header+content+footer,encoding='utf8')

if __name__=='__main__':
    summary,details=run()
    for tag in ['기존 추출','단일 유지','추가 후보','세부 후보']:
        group=[a for a in summary if a['상태']==tag]
        print(tag,len(group),sum(bool(a['금액비교']) for a in group),sum(a['금액비교'] for a in group),sum(a['근접'] for a in group),sum(a['전행근접'] for a in group))
    print(Counter(t['연결근거'] for t in details))
    print([a['기업'] for a in summary if a['기준변경']])
    print([(t['기업'],t['공시명'],t['에픽명'])for t in details if t['연결근거']=='구명칭'])
    report(summary,details)

