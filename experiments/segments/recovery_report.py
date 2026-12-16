"""Compare DART-only replay with the separate Hankyung key."""
from etf_universe import ROOT,s,rows,Counter,csv
from html import escape
from collections import defaultdict
from table_search50 import SCALES
from pathlib import Path
read=s.read
prior=read(ROOT/'downstream.json')
after=read(ROOT/'downstream_recovery.json')
cases=rows(ROOT/'review.csv')
old={v['코드']:v['세부'] for v in rows(ROOT/'audit97.csv') if v['기존']=='누적 일치 표 미확보'}
trace=read(ROOT/'audit.json')
def outcome(x,target):
    if not x.get('rows'):return '미확정'
    return '일치' if abs(x['amount']-target)*1000<=abs(target) else '차이'
def amt(x):return f'{x:,}' if x!=None else '—'
def link(n):return f'<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={n}" target="_blank">DART 원문 ↗</a>'
def save(name,data):
    with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
comments={
'LS에코에너지':'지역과 사업부문 열이 함께 있어 지역 전용으로 걸러짐. 사업부문 열의 법인명과 연결조정 사용. 자회사 사업을 추가 분석하지 않음.',
'오이솔루션':'연구개발비 표의 매출액은 비율 분모로만 쓰임. 연결 주석에서 모듈과 소자 부문을 확인.',
'웹젠':'사업의 개요 내 사업부문별 재무현황 요약. 단일 부문 이름과 누적 영업수익을 연결.',
'한미글로벌':'영업부문 주석의 국가별 표 제외. 연결 주석 16에서 계약 유형별 수익을 가져옴.',
'화승엔터프라이즈':'기타 참고사항의 요약 재무현황에서 매출액 행만 선택. 연결 주석의 지역별 표 제외.',
'휴온스글로벌':'국내·수출 및 국가별 표 제외. 같은 주석 안에서 단위가 표 첫 행에 들어간 T283을 복구.',
'원익머트리얼즈':'지역·수익 인식 시기 표만 확인. 사업별 분해 보류.',
'파크시스템스':'지역별·수익 인식 시기·수주 표 제외.',
'큐리오시스':'단일 사업부문 표기만 확인. 명칭과 제품별 누적 금액 분해 미확보.',
'한국토지신탁':'고유계정과 신탁계정의 범위가 다름. 영업수익 항목별 연결 검산 미확보.',
'대원전선':'이전 단계에서 검산한 전선과 알루미늄휠 표 결합을 유지.',
'액트로':'이전 잠정 품목 표 대신 연결 주석의 사업부 표를 우선.'
}
cards=[];results=[];ab=[];source=[]
for v in cases:
    if not v['한경원']:continue
    c=v['코드'];name=v['기업'];target=int(v['한경원'])
    a=after.get(c,{});before=prior.get(c,{})
    result=outcome(a,target);prev=outcome(before,target)
    ab.append(dict(기업=name,코드=c,기존=prev,추가탐색후=result,금액=a.get('amount'),한경원=target,표=a.get('table'),상태=a.get('state'),구분=a.get('scope')))
    if c not in old:continue
    info=read(ROOT/'recovery'/(c+'.json'))
    orig=trace[c]['hits']; hits=info['hits']
    sc=a.get('scope') or ('사업부' if a['rows'] and a.get('candidate','').startswith('MERGE_SEG') else '미확정')
    tid=a.get('table','');title=' / '.join(dict.fromkeys(h['title'] for h in hits if h['table'] in tid.split('+')))
    if not title and a['rows']:title='주요 제품 및 서비스'
    grp=old[c];label=comments.get(name,'')
    grouped=defaultdict(int);evidence=[]
    for r in a['rows']:
        grouped[r['name']]+=r['krw']
        source.append(dict(기업=name,코드=c,분류=sc,명칭=r['name'],금액원=r['krw'],표=r['table'],명칭셀=r['label'],금액셀=r['value'],원본=r['raw'],부호처리=r.get('sign',''),접수번호=a['receipt']))
        evidence.append(escape(f"{r['table']} {r['value']} · {r['name']} · {amt(r['krw'])}원 {r.get('sign','')}"))
    if a['rows']:
        assert a['amount']==sum(grouped.values()) and not a['allow_theme']
        assert len({(r['table'],r['value']) for r in a['rows']})==len(a['rows'])
        assert abs(a['amount']-a['statement']['TQA'])*2<=len(a['rows'])*SCALES[a['unit']]
    labels=' / '.join(f'{k} {amt(g)}원' for k,g in grouped.items())
    init=', '.join(i[0]+' '+i[1] for i in orig)
    evidence2=''.join(f"<li>{escape(h['title'])} · {h['table']} {h['cell']} · {escape(h['raw'])} {h['unit']}<br>{escape(h['text'])}</li>" for h in hits)
    results.append(dict(기업=name,코드=c,기존그룹=grp,분류=sc,이전=prev,판정=result,표=tid,목차=title,금액원=a.get('amount'),한경원=target,공시누적원=a['statement']['TQA'],항목=labels,기존발견셀=init,비고=label))
    cards.append(f"""<details class="company" data-g="{grp}" data-s="{sc}"><summary><strong>{escape(name)}</strong><span>{sc}</span><span>{tid}</span><span>{amt(a.get('amount'))}</span><b>{result}</b></summary>
    <article>{grp}　·　{c}　·　{link(a['receipt'])}<p>{escape(label)}</p>
    <h3>{escape(title)}　{escape(a.get('method',''))}</h3><p>{escape(labels)}</p>
    <p>공시 누적 {amt(a['statement']['TQA'])}원　·　한경 {amt(target)}원　·　기존 탐지 셀 {init or '없음'}</p>
    <details><summary>채택한 원문 셀 {len(evidence)}개</summary>{'<br>'.join(evidence)}</details>
    <details><summary>금액 검색 결과와 원문 발췌 {len(hits)}건</summary><ul>{evidence2}</ul></details></article></details>""")
assert len(results)==52 and len(ab)==715
save('recovered52.csv',results);save('recovered_cells.csv',source);save('recovered715.csv',ab)
def options(k):return ''.join(f'<option value="{n}">{n} · {cnt}</option>' for n,cnt in Counter(x[k] for x in results).items())
summary=Counter(x['분류'] for x in results)
print(summary,Counter(x['추가탐색후'] for x in ab))
print([x['기업'] for x in results if x['이전']=='일치'])
print(Counter((x['기존그룹'],x['판정']) for x in results))
html=f"""<!doctype html><html lang="ko"><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>누적 매출 재탐색 · 52개사</title>
<style>body{{max-width:1160px;margin:auto;background:#eff4f7;color:#153045;font:15px/1.7 'Malgun Gothic',sans-serif}}header,article,nav{{padding:20px}}header{{background:#113045;color:white}}header a{{color:#87f2d1}}nav{{position:sticky;top:0;background:white}}select,input{{padding:10px;border:1px solid #cddbe2;border-radius:7px;max-width:100%}}details{{margin:7px 0;background:white;border-radius:9px;overflow-wrap:anywhere}}summary{{cursor:pointer;padding:14px}}.company>summary,.legend{{display:grid;grid-template-columns:1.3fr 1fr 1fr 1.2fr .6fr;padding:14px}}summary:hover{{background:#d2f1ea}}strong{{font-size:17px}}a,b,h3{{color:#05776a}}li{{margin:14px}}@media(max-width:760px){{.company>summary{{grid-template-columns:1fr 1fr}}.legend{{display:none}}nav{{position:static}}}}</style>
<header>2026년 1–9월　/　DART × 한경 FS-Q<h1>누적 매출 재탐색　52개사</h1>
<p>{'　·　'.join(k+' '+str(x) for k,x in summary.items())}</p>
한경 3개 분기 매출 합계 대비 허용 차이 0.1% · 단위 원. 모두 검토용 후보이며 합계 일치는 사업부명이나 항목별 금액까지 검증했다는 뜻이 아닙니다.
<p><a href="recovered52.csv">기업별 결과</a>　<a href="recovered_cells.csv">원문 셀</a>　<a href="recovered715.csv">715개사 전후 비교</a></p></header>
<nav><input placeholder="기업명 또는 근거 검색"> <select><option value="">기존 그룹 전체</option>{options('기존그룹')}</select> <select><option value="">분류 전체</option>{options('분류')}</select>　<output></output></nav>
<div class=legend><span>기업 · 클릭해 근거 보기</span><span>분류</span><span>선택 표</span><span>잠정 금액</span><span>한경 합계</span></div>{''.join(cards)}
<script>function update(){{let n=0,[g,s]=document.querySelectorAll('select'),q=document.querySelector('input').value.toLowerCase();for(let el of document.querySelectorAll('.company')){{el.hidden=!!((g.value&&g.value!==el.dataset.g)||(s.value&&s.value!==el.dataset.s)||!el.textContent.toLowerCase().includes(q));if(!el.hidden)n++}}document.querySelector('output').textContent=n+'개사'}}document.querySelector('nav').oninput=update;update()</script></html>"""
(ROOT/'recovered52.html').write_text(html,encoding='utf8')

