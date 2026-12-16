"""Report from frozen extraction; key is only read by the evaluator."""
from code765_key import verify,root,read,sha,sys,save
from collections import Counter,defaultdict
from html import escape
import csv,re
w=root/sys.argv[1]
man=verify(w)
hk=read(w/'fsq.json')
assert set(hk)==set(man)
sample=root/'sample200_20261215'
same={} if (w/'universe.json').exists() else read(sample/'manifest.json')
half='half' in read(w/'isolation.json')
if not half:assert all(man[c]==digest for c,(stage,digest) in same.items())
def near(a,b):return abs(a-b)*1000<=abs(b)
def num(n):return '—' if n==None else f'{n:,}'
def dump(name,l):
    with (w/name).open('w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.DictWriter(fp,fieldnames=l[0]);writer.writeheader();writer.writerows(l)
def metric(d,k):return dict(Counter(r[k] for r in d))
rows=[];cells=[];cards=[];groups=[]
for c in sorted(man,key=lambda c:read(w/'output'/(c+'.json'))['company']):
    p=c+'.json';a=read(w/'output'/p);name=a['company'];rs=a['rows']
    assert c==a['code']
    got=a.get('amount');b=hk[c];t=b.get('target');h=b.get('rows',[])
    st=a.get('statement',{});y=st.get('HYA' if half else 'TQA')
    state='평가 제외' if t is None else '미확정' if got==None else '합계 일치' if near(got,t) else '금액 차이'
    issue=''
    if not rs:
        issue=('6월 반기 XML 없음' if half else '9월 분기 XML 없음') if not a.get('receipt') else '누적 기준 미확보' if y==None else '기준액 0원' if not y else '구성 항목 미확정'
    else:
        assert got==sum(x['krw'] for x in rs)
        assert len({(x.get('table',a['table']),x['value']) for x in rs})==len(rs)
    row='비교 불가' if not rs or not h or any(item[1] is None for item in h) else '행 수 다름' if len(rs)!=len(h) else '행 금액 일치' if all(near(x,z) for x,z in zip(sorted(i['krw'] for i in rs),sorted(i[1] for i in h))) else '행 금액 차이'
    receipt=a.get('receipt','');tid=a.get('table','')
    label=a.get('scope','추가 검산' if rs else '미확정')
    first=read(w/'first'/p) if receipt else {}
    route='XML 없음' if not receipt else '추가 검산' if rs and not first['rows'] else '1차 추출' if rs else '미확정'
    agg=defaultdict(int);lines=[]
    named=w/'paths'/'output'/p
    details=read(named)['rows'] if half and named.exists() else rs
    for x in details:
        n=x.get('display_name',x['name']);agg[n]+=x['krw']
        ref=x.get('table',tid)+' '+x['value']
        if x.get('prior'):ref+=' + 반기 '+x['prior']['table']+' '+x['prior']['value']
        lines.append(f"<tr><td>{escape(n)}</td><td>{num(x['krw'])}</td><td>{escape(ref)}</td></tr>")
        cells.append(dict(기업=name,코드=c,분류=label,항목=x['name'],원=x['krw'],표와셀=ref,명칭셀=x['label'],원문=x['raw'],부호처리=x.get('sign',''),접수번호=receipt,한경평가=state))
    for n,amount in agg.items():groups.append(dict(기업=name,코드=c,분류=label,명칭=n,항목합계원=amount,표=tid,한경평가=state))
    delta=got-t if got!=None and t!=None else None
    d=dict(기업=name,코드=c,합계판정=state,행비교=row,경로=route,분류=label,추출원=got,한경원=t,차이원=delta,공시누적원=y,기준=st.get('scope',''),추출행=len(rs),한경행=len(h),표=tid,방법=a.get('method',''),미확정사유=issue,평가제외사유=b['reason'],접수번호=receipt,기존200표본='포함' if c in same else '기타')
    rows.append(d)
    dart=f'<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}" target="_blank">DART 원문 ↗</a>' if receipt else ''
    ht=''.join(f'<tr><td>{escape(n)}</td><td>{num(v)}</td><td>FS-Q {j}행</td></tr>' for n,v,j in h)
    desc=' · '.join(escape(v) for v in [issue,b['reason'],a.get('method',''),tid,st.get('scope',''),a.get('notice','') if a.get('notice') else ''] if v)
    cards.append(f"""<details data-k="{state}|{row}|{label}|{d['기존200표본']}"><summary><strong>{escape(name)} <small>{c}</small></strong><span>{label}</span><span>{num(got)}</span><span>{num(t)}</span><b>{state}</b><span>{row}</span></summary>
    <article>{dart}　{desc}<p>공시 누적 {num(y)}원　·　추출액과 한경 차이 {num(delta)}원</p>
    <div><section>추출 {len(rs)}행 · 원문 셀<table>{''.join(lines)}</table></section><section>한경 {len(h)}행 · {' + '.join(b.get('cols',[]))}<table>{ht}</table></section></div></article></details>""")
dump('companies.csv',rows);dump('cells.csv',cells);dump('grouped.csv',groups)
dump('exceptions.csv',[d for d in rows if d['합계판정'] in ('미확정','금액 차이')])
counts=metric(rows,'합계판정')
stats=dict(totals=counts,scope=metric(rows,'분류'),exact_rows=metric([r for r in rows if r['합계판정']=='합계 일치'],'행비교'),missing=metric([r for r in rows if r['합계판정']=='미확정'],'미확정사유'),excluded=metric([r for r in rows if r['합계판정']=='평가 제외'],'평가제외사유'),reproduced=None if half else len(same),paths=metric(rows,'경로'))
print(stats);save(w/'summary.json',stats)
print('차이',[r['기업'] for r in rows if r['합계판정']=='금액 차이'])
def opt(k):return ''.join(f'<option value="{n}">{n} ({x})</option>' for n,x in metric(rows,k).items())
total=len(rows)-counts['평가 제외']
html=f"""<!DOCTYPE html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>사업부 매출 · {len(man)}개사</title>
<style>*{{box-sizing:border-box}}body{{margin:auto;background:#f2f5f9;color:#17334a;font:15px/1.7 'Malgun Gothic',sans-serif;font-variant-numeric:tabular-nums}}header{{background:#123146;color:white;padding:28px 4%}}h1{{margin:3px 0 14px}}header a{{color:#aeeadc}}main,nav{{padding:12px 4%}}nav{{background:white;position:sticky;top:0;box-shadow:0 2px 7px #17334a14}}input,select{{border:1px solid #b7c9d7;background:white;border-radius:7px;padding:9px 11px;margin:3px;font:inherit;color:inherit}}summary,.head{{display:grid;grid-template-columns:1.4fr 1fr 1.25fr 1.25fr .8fr 1fr;gap:8px;padding:14px;align-items:center}}summary{{cursor:pointer}}summary:hover{{background:#def5ef}}details{{background:white;border-radius:8px;margin:5px 0}}details[open]{{outline:2px solid #2c9789}}article{{padding:16px;overflow-wrap:anywhere}}article div{{display:grid;grid-template-columns:1fr 1fr;gap:18px}}table{{width:100%;font-size:14px}}td{{background:#f1f6fa;padding:6px}}td:nth-child(2){{text-align:right}}strong{{font-size:17px}}small,.head{{color:#62798a}}b,a{{color:#007767}}[data-k^="금액 차이"] b,[data-k^="미확정"] b{{color:#b84a16}}[data-k^="평가 제외"] b{{color:#697c89}}h2{{color:#a8f4df}}@media(max-width:990px){{summary{{grid-template-columns:1fr 1fr}}article div{{display:block}}nav{{position:static}}.head{{display:none}}}}</style>
<header>2026년 1–9월　/　Python 단독 재실행<h1>사업부 매출 검토　{len(man)}개사</h1>
<h2>합계 일치 {counts['합계 일치']} / {total}개사 ({counts['합계 일치']/total:.2%})　·　금액 차이 {counts['금액 차이']}　·　미확정 {counts['미확정']}　·　평가 제외 {counts['평가 제외']}</h2>
한경 FS-Q 3개 분기 합산 대비 허용 차이 0.1% · 금액 단위 원 · 원문 금액순 대조 시 명칭은 무시합니다.<br>합계 일치만으로 사업부 구성이 검증되지는 않습니다. 추출액은 연결조정과 품목·수익유형 등 대체 항목을 포함할 수 있습니다.
<p><a href="companies.csv">기업별 결과</a>　<a href="cells.csv">원문 셀</a>　<a href="grouped.csv">동일 명칭 합산</a>　<a href="exceptions.csv">차이·미확정</a>　<a href="isolation.json">실행 기록</a></p></header>
<nav><input placeholder="기업명·종목코드·항목 검색"><select><option value="">전체 합계 판정</option>{opt('합계판정')}</select><select><option value="">전체 행 비교</option>{opt('행비교')}</select><select><option value="">전체 분류</option>{opt('분류')}</select><select><option value="">전체 표본</option><option value="포함">직전 200개사</option><option value="기타">나머지 565개사</option></select>　<output></output></nav>
<main><div class=head><span>기업 · 클릭해 근거 보기</span><span>추출 분류</span><span>추출 누적액</span><span>한경 누적액</span><span>합계 판정</span><span>행 비교</span></div>{''.join(cards)}</main>
<script>const items=Array.from(document.querySelectorAll('details'),e=>[e,e.dataset.k.split('|'),e.textContent.toLowerCase()]);function update(){{let n=0,q=document.querySelector('input').value.trim().toLowerCase(),f=Array.from(document.querySelectorAll('select'),s=>s.value);for(let [e,k,t] of items){{e.hidden=!t.includes(q)||f.some((v,i)=>v&&v!==k[i]);if(!e.hidden)n++}}document.querySelector('output').textContent=n+'개사'}}document.querySelector('nav').oninput=update;update()</script></html>"""
if half:
    html=html.replace('1–9월','1–6월').replace('3개 분기 합산','1·2분기 합산').replace('<a href="grouped.csv">동일 명칭 합산</a>','<a href="paths/index.html">매출유형·품목 보기</a>').replace('직전 200개사','기존 200개사 표본')
assert html.count('<details ')==len(man)
(w/'index.html').write_text(html,encoding='utf8')

