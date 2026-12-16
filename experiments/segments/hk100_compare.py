"""Offline, one-way comparison of frozen extraction with Hankyung FS-Q."""
from hk100_source import *
from collections import Counter,defaultdict
from html import escape
import re,unicodedata
def norm(n):
    t=re.sub(r'\s+','',unicodedata.normalize('NFKC',n).lower())
    return re.sub(r'(?<=.)(사업부문|사업부|사업|부문)$','',t)
def close(x,y):
    return None if x is None or y is None else abs(x-y)*1000<=abs(y)
def fmt(v):
    if v is None:return '—'
    if type(v)==int:return f'{v:,}'
    return escape(str(v))
def csvout(file,rows):
    with (out/file).open('w',encoding='utf-8-sig',newline='') as fp:
        w=csv.DictWriter(fp,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)
def table(rows):
    if not rows:return ''
    return '<div class="scroll"><table><tr>'+''.join('<th>'+fmt(k)+'</th>' for k in rows[0])+'</tr>'+''.join('<tr>'+''.join('<td>'+fmt(v)+'</td>' for v in r.values())+'</tr>' for r in rows)+'</table></div>'
db=read(out/'source.json')
manifest=read(base/'routing/manifest.json')
assert len(db)==len(manifest)==100 and set(db)==set(manifest)
results=[];pairs=[];cards=[];raw=[];source=[]
for c,b in db.items():
    name=b['name']
    file=base/'routing'/(c+'.json')
    assert sha(file)==manifest[c] and sha(Path(b['path']))==b['sha']
    pred=read(file)
    assert pred['code']==c and pred['receipt']==b['receipt']
    h=[i for i in b['rows'] if i['role'] in ('segment','adjustment','mixed')]
    separate=[i for i in b['rows'] if i['section']=='(별도기준)' and not i['label'].startswith('-')]
    if not h:h=separate
    meta=next((r for r in b['rows'] if r['metric']=='sales'),None)
    total=meta['total'] if meta else None
    got=sum(x['krw'] for x in pred['cells']) if pred['cells'] else None
    group=defaultdict(list)
    for x in pred['cells']:
        group[norm(x['name'])].append(x)
        raw.append(dict(기업=name,코드=c,표=pred['table'],사업부명=x['name'],금액=x['krw'],명칭셀=x['label'],금액셀=x['value']))
    flags=Counter(norm(x['label']) for x in h)
    used=set();detail=[]
    def pair(r,k):
        xs=group.get(k,[])
        hv=r['total'] if r else None
        dv=sum(x['krw'] for x in xs) if xs else None
        gap=dv-hv if dv!=None and hv!=None else None
        label=' / '.join(dict.fromkeys(x['name'] for x in xs))
        verdict=('한경 대응 없음' if not r else '추출 대응 없음' if not xs else '한경 분기 누락' if hv==None else '일치' if close(dv,hv) else '금액 차이')
        ref=', '.join(j+str(r['i']) for j in b['cols'] if j) if r else ''
        detail.append(dict(판정=verdict,한경명칭=r['label'] if r else '',추출명칭=label,한경누적=hv,추출합계=dv,차이=gap,차이율=f'{gap/hv:+.3%}' if hv and gap!=None else '',한경셀=ref,추출셀=' '.join(x['value'] for x in xs)))
    for r in h:
        k=norm(r['label'])
        if k in group and flags[k]==1:used.add(k);pair(r,k)
        else:pair(r,None)
    for k in group:
        if k not in used:pair(None,k)
    hits=sum(x['판정']=='일치' for x in detail)
    totalcheck='비교 불가' if close(got,total)==None else '일치' if close(got,total) else '차이'
    skip=''
    if not all(b['cols']):skip='한경 3분기 없음'
    elif not h:skip='한경 사업부 자료 없음'
    elif any(x['total']==None for x in h):skip='한경 일부 분기 누락'
    elif {x['label'] for x in h}=={'내수','수출'}:skip='한경 내수·수출만'
    elif separate and h==separate:skip='한경 별도 기준'
    status=skip or ('추출 없음' if not group else '명칭·구성 차이' if len(used)!=len(h) or len(used)!=len(group) else '금액 차이' if hits!=len(h) else '전 행 일치')
    eligible=not skip and bool(group)
    source_rows=[]
    for x in b['rows']:
        row=dict(행=x['i'],구분=x['section'],항목=x['label'],Q1=x['values'][0],Q2=x['values'][1],Q3=x['values'][2],누적=x['total'],평가='대상' if x in h else '전사' if x==meta else '참고')
        source_rows.append(row)
        source.append(dict(기업=name,코드=c,**row))
    same_amount=eligible and len(h)==len(group) and all(close(dv,hv) for dv,hv in zip(sorted(sum(x['krw'] for x in xs) for xs in group.values()),sorted(x['total'] for x in h)))
    results.append(dict(기업=name,코드=c,사업부평가=status,전사평가=totalcheck,한경전사=total,추출합계=got,전사차이=got-total if got!=None and total!=None else None,한경행수=len(h),추출고유명칭수=len(group),추출셀수=len(pred['cells']),명칭대응=len(used),명칭금액일치=hits,금액목록일치='예' if same_amount else '아니오' if eligible else '',평가대상='예' if eligible else '아니오',표=pred['table'],접수번호=pred['receipt'],한경파일=b['path'],FS_Q분기열=' '.join(b['cols'])))
    pairs.extend(dict(기업=name,코드=c,사업부평가=status,**x) for x in detail)
    src=Path(b['path']).resolve().as_uri()
    audit=(base/'routing/audit.html').resolve().as_uri()
    cards.append(f'''<details data-status="{status}" data-total="{totalcheck}" data-name="{fmt(name)} {c}"><summary><b>{fmt(name)}</b> {c}　<strong>{status}</strong>　명칭·금액 {hits}/{len(h)}행　|　전사 {totalcheck}</summary>
    <p>한경 전사 {fmt(total)}원　·　추출 합계 {fmt(got)}원　·　차이 {fmt(results[-1]['전사차이'])}원</p>
    <p><a href="{src}">한경 원본 엑셀</a>　FS-Q {' · '.join(b['cols'])}　|　<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={pred['receipt']}">DART 공시</a>　{pred['table']}　·　추출 {len(pred['cells'])}셀 → 명칭 {len(group)}개</p>
    {table(detail)}<details><summary>한경 분기별 원자료 · 원 단위 환산</summary>{table(source_rows)}</details><details><summary>추출 원문 명칭과 합산 전 금액</summary>{table([dict(명칭=x['name'],금액=x['krw'],명칭셀=x['label'],금액셀=x['value']) for x in pred['cells']])}</details></details>''')
for fn,rows in [('summary',results),('comparison',pairs),('hankyung_quarters',source),('extracted',raw)]:csvout(fn+'.csv',rows)
cnt=Counter(x['사업부평가'] for x in results);tot=Counter(x['전사평가'] for x in results)
valid=[x for x in results if x['평가대상']=='예']
print(cnt,tot,len(valid))
print({k:sum(x[k] for x in valid) for k in ['한경행수','추출고유명칭수','명칭대응','명칭금액일치']})
print('same amount',sum(x['금액목록일치']=='예' for x in valid))
print([(x['기업'],x['사업부평가']) for x in valid if x['사업부평가']!='명칭·구성 차이'])
print(Counter(x['사업부평가'] for x in results if x['전사평가']=='일치'))
opts=''.join(f'<option value="{k}">{k} {v}</option>' for k,v in cnt.items())
(out/'index.html').write_text('''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>한경에이셀 대조 · 100개사</title>
<style>body{font:16px/1.65 "Malgun Gothic",sans-serif;max-width:1230px;margin:30px auto;padding:0 12px;background:#f1f5f8;color:#16364a}details,nav,input,select{border-radius:9px;padding:14px;background:white;border:1px solid #d6e0eb;margin:8px 0}summary{cursor:pointer}b{font-size:20px}strong,a{color:#006951}nav{position:sticky;top:0}header{padding:22px;background:#12334a;color:white;border-radius:12px}header b{font-size:24px}td,th{padding:8px;white-space:nowrap;border-bottom:1px solid #dae3ea;text-align:right}td:nth-child(-n+3){text-align:left}th{background:#e7f2f6}table{width:100%;border-collapse:collapse}.scroll{overflow:auto;max-height:500px}input,select{font-size:15px}details[data-status="전 행 일치"]{border-left:5px solid #008976}</style>
<header>2026년 1~9월　/　100개사　/　원 단위<h1>한경에이셀 사업부별 매출 대조</h1>'''+f'''<b>사업부 전 행 일치 {cnt['전 행 일치']} / {len(valid)}개사　·　전사 금액 일치 {tot['일치']} / {100-tot['비교 불가']}개사</b></header>
<p>한경 FS-Q 1~3분기 합산액과 저장된 재탐색 결과를 대조했습니다. 명칭은 공백과 영문 대소문자, 끝의 사업·사업부·사업부문·부문을 정리했습니다. 추출 쪽 동일 명칭은 부호를 유지해 합산했습니다. 명칭이 다른 행을 금액으로 연결하지 않았습니다.</p>
<p>전 행 일치는 한경 상위 항목과 조정 행까지 빠짐없이 대응되고 각 금액 차이가 한경 금액의 0.1% 이내일 때입니다. 한경 0원은 정확히 0원만 인정합니다. 지역·세부 내역은 제외하고, 별도 기준만 있거나 분기가 누락된 경우와 추출이 없는 경우는 별도로 표시합니다. 명칭·구성 차이에는 동의어와 공시 분류 차이도 포함됩니다.</p>
<nav><input id="q" placeholder="기업명 또는 코드"> <select id="s"><option value="">전체 100개사</option>{opts}</select> <select id="t"><option value="">전사 전체</option><option>일치</option><option>차이</option><option>비교 불가</option></select> <span id="count">100개사</span>　<a href="summary.csv">요약</a>　<a href="comparison.csv">행별 대조</a>　<a href="hankyung_quarters.csv">한경 분기별 금액</a></nav><main>'''+''.join(cards)+'''</main><script>document.oninput=()=>{let n=0;const v=k=>document.getElementById(k).value;for(const d of document.querySelectorAll('main>details')){d.hidden=!d.dataset.name.toLowerCase().includes(v('q').toLowerCase())||!!v('s')&&d.dataset.status!==v('s')||!!v('t')&&d.dataset.total!==v('t');if(!d.hidden)n++}document.getElementById('count').textContent=n+'개사'}</script></html>''',encoding='utf8')

