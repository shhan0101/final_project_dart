from pathlib import Path
import json,hashlib,collections
def pinned(p,h):
 b=p.read_bytes()
 if hashlib.sha256(b).hexdigest()!=h:raise ValueError(p)
 return b
base=Path('results')
key='611a882a8897bc323dbbfb82a9fd3dd06b82b22c7403e2004914a0729e4754ee'
pk='cf276b51a24f759821694948c5828dfc18f58ca49760a66677e0e7efe1f0d51d'
h='7ca3d7d222964d7d286e1e85b4f5abb200fc95131f832355bba9a82cec314418'
d=base/'all_table_candidates'/key/'trial50'
snap=json.loads(pinned(d/('packets-'+pk+'-gpt-6-luna')/('keep-rounded-'+h+'.json'),h))
rs=snap['results']
assert len(rs)==len(set(x['code'] for x in rs))==50
meta={r['code']:r for r in map(json.loads,pinned(d.parent/'filings.jsonl',key).splitlines()) if r['code'] in {x['code'] for x in rs}}
import openpyxl,io
def load(c):
 f=base/('epic_excel' if meta[c]['market']=='KOSPI' else 'epic_excel_kosdaq')/(c+'.xlsx')
 if not f.exists():return [],None
 raw=f.read_bytes()
 w=openpyxl.load_workbook(io.BytesIO(raw),data_only=True,read_only=True)
 assert str(w['Cover']['D9'].value).removeprefix('A')==c
 q=list(w['FS-Q'].iter_rows(max_row=65,max_col=58,values_only=True))
 w.close()
 return q,hashlib.sha256(raw).hexdigest()
out=base/'evaluation_only'/('review50-'+h[:12])
out.mkdir(exist_ok=True)
cache=out/'reference.json'
if not cache.exists():
 data={}
 for c in meta:
  q,digest=load(c)
  data[c]=dict(sha=digest,rows=[[r[1],*r[55:58]] for r in q])
 cache.write_text(json.dumps(data,default=str,ensure_ascii=False),encoding='utf8')
data=json.loads(cache.read_bytes())
import re,html
from decimal import Decimal
def esc(s):return html.escape(str(s))
def money(v):return '—' if v is None else f'{v/1e6:,.2f}'
def won(x):return round(Decimal(str(x))*1000000) if type(x) in (int,float) else None
def norm(s):return re.sub(r'사업부문|사업부|부문|사업|[ ()]','',s).lower()
def tag(x):return '<small>'+esc(x)+'</small>'
def grid(head,body):
 return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+x+'</td>' for x in r)+'</tr>' for r in body)+'</tbody></table></div>'
pages=[]
stats=collections.Counter()
for rec in rs:
 c=rec['code'];r=meta[c];res=rec['result'];g=res['selected'];s=r['statement'];q=data[c]['rows']
 assert '백만원' in q[6][0] and [str(x)[:7] for x in q[6][1:]]==['2026-03','2026-06','2026-09']
 assert sum(x['won'] for x in g['rows'])==s['TQA']+g['gap']
 def amount(x):
  a=list(map(won,x[1:]))
  return sum(a) if None not in a else None
 total=amount(q[8])
 assert q[8][0] in ('매출액','영업수익') and q[10][0] in ('사업부별 매출액','매출총이익')
 stop=next(i for i,x in enumerate(q) if x[0]=='매출총이익')
 ref=[];raw=[];group='';flags=set()
 for i,x in enumerate(q[11:stop],12):
  n=str(x[0] or '').strip();a=amount(x)
  if n.startswith('(') and all(y is None for y in x[1:]):group=n
  raw.append([esc(n)+tag('FS-Q '+str(i)),*[money(won(y)) for y in x[1:]],money(a)])
  if group:flags.add(group)
  if group in ('(지역별)','(구분류 기준)') or n.startswith('- '):continue
  if any(y is not None for y in x[1:]):ref.append((i,n,a))
 left=list(g['rows']);pairs={};used=set()
 for mode in ('명칭','금액 유사'):
  for j,x in enumerate(left):
   if j in pairs:continue
   def match(x,b):
    i,n,a=b
    if mode=='명칭':return norm(n)==norm(x['name']) and bool(norm(n))
    return a and abs(x['won']-a)<=abs(a)*.01
   opts=[b for b in ref if b[0] not in used and match(x,b)]
   if len(opts)==1 and sum(match(y,opts[0]) or 0 for k,y in enumerate(left) if k not in pairs)==1:
    pairs[j]=(opts[0],mode);used.add(opts[0][0])
 body=[];count=0
 for j,x in enumerate(left):
  (i,n,a),mode=pairs.get(j,((0,'—',None),'미대응'))
  diff=x['won']-a if a is not None else None
  ok=diff is not None and abs(diff)<=abs(a)*.01
  count+=int(ok)
  body.append([esc(x['name'])+tag(str(g['table'])+' · '+x['cell']+(' · 조정' if x['adj'] else '')),money(x['won']),esc(n)+(tag('FS-Q '+str(i)) if i else ''),money(a),money(diff),'<b class="'+('ok' if ok else 'warn')+'">'+(mode if ref else '자료 없음')+'</b>'])
 for i,n,a in ref:
  if i not in used:body.append(['—','—',esc(n)+tag('FS-Q '+str(i)),money(a),'—','미대응'])
 status='행별 근접' if count==len(left)==len(ref) else '구성 검토' if ref else '비교 자료 부족'
 stats[status]+=1
 name=esc(r['name']);method='가중치 보완' if res.get('source') else '모델 선택'
 desc=esc(f"{method}  ·  후보 {res['number']}  ·  {g['source']} {g['table']}  ·  {g['method']}  ·  원문 {g['unit']}")
 note=' '.join(sorted(flags))
 if not raw:note='한경 FS-Q에 사업부별 매출 구간이 없습니다.'
 elif not ref:note+=' 세 분기 비교가 가능한 상위 행을 확인하세요.'
 elif not any(x[2] is not None for x in ref):note+=' 세 분기 금액을 모두 갖춘 행이 없습니다.'
 delta=s['TQA']-total if total is not None else None
 metrics=''.join('<div>'+tag(l)+'<strong>'+money(a)+'</strong></div>' for l,a in [('DART 전사 · '+s['scope'],s['TQA']),('한경 전사 · 분기 합',total),('전사 차이',delta),('선택 표 합 − DART',g['gap'])])
 page=f"""<article id="c{c}" data-name="{name} {c}" data-status="{status}" data-mode="{method}" hidden>
 <a class="dart" href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo={r['receipt']}" target="_blank" rel="noreferrer">DART 원문 ↗</a>
 <h2>{name} <span>{c} · {status}</span></h2><p>{desc}</p><section>{metrics}</section>
 <h3>사업부별 비교 <span>금액이 1% 이내인 대응 행 {count}개</span></h3>
 <p class="warn">{esc(note)}</p>
 {grid(['DART 선택 항목','누적액','한경 항목','분기 합','차이','대응 근거'],body)}
 <details open><summary>한경 FS-Q 원본 · BD~BF열</summary>{grid(['한경 항목','1분기','2분기','3분기','누적액'],[[esc(q[8][0]),*[money(won(y)) for y in q[8][1:]],money(total)]]+raw)}</details>
 <details><summary>DART 선택 표 · 셀과 원문 값</summary>{grid(['항목','셀','원문','백만 원'],[[esc(x['name']),esc(x['cell']),esc(x.get('raw','')),money(x['won'])] for x in left])}</details></article>"""
 pages.append(page)
print(stats)
template="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>사업부 매출 검토 | 50개사</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f4f6fa;color:#182f46;font:14px/1.55 'Malgun Gothic',sans-serif;font-variant-numeric:tabular-nums}header{background:#11304b;color:white;padding:17px 3%;font-size:19px;font-weight:bold}header span{color:#bdd7ed}span{font-size:13px;color:#526c84;font-weight:normal;margin-left:10px}main{display:grid;grid-template-columns:248px minmax(0,1fr);gap:22px;margin:20px auto;width:95%;max-width:1550px}aside{position:sticky;top:10px;height:calc(100vh - 105px);display:flex;flex-direction:column}input,select,button{background:white;border:1px solid #d5dfe7;color:inherit;border-radius:7px;padding:10px;font:inherit;cursor:pointer}input,select{margin-bottom:6px}nav{overflow:auto}nav button{display:block;width:100%;text-align:left;margin:4px 0;padding:8px 11px}button.active{background:#d9f3ee;color:#00594e;border-color:#47a796}small{display:block;color:#59728a;font-size:12px}article,footer{border:1px solid #dde4ec;border-radius:12px;padding:20px;background:white}h2,h3,p{margin:0 0 10px}h2{font-size:24px}h3{margin-top:22px}p,footer{color:#52677e}section{display:grid;grid-template-columns:repeat(4,1fr);gap:7px}section div{background:#f0f5fa;border-radius:8px;padding:12px}strong{font-size:17px}table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:right;padding:10px;border-bottom:1px solid #e3eaf0;white-space:nowrap}th{background:#edf3f8}td:first-child,th:first-child,article>div td:nth-child(3),article>div th:nth-child(3){text-align:left;white-space:normal;min-width:100px}tr:hover{background:#f2fbfa}.scroll{overflow:auto}.ok,.dart{color:#007668}.warn{color:#a64f10}.dart{float:right}summary{cursor:pointer;padding:14px 0;font-weight:bold}footer{margin-top:12px;font-size:13px}#controls{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px}@media(max-width:980px){section{grid-template-columns:repeat(2,1fr)}main{grid-template-columns:205px minmax(0,1fr);gap:8px}article{padding:10px}}@media(max-width:680px){main{display:block}aside{position:static;height:235px}}</style>
<header>1차 사업부 매출 검토 <span>2026년 1~9월 　DART × 한경 　단위 백만 원</span></header>
<main><aside><input id="q" placeholder="회사명 또는 종목코드"><select id="filter"><option value="">전체 50개사</option>OPTIONS<option>가중치 보완</option></select><nav></nav></aside><div>
<div id="controls"><button id="prev">← 이전</button><b id="pos"></b><button id="next">다음 →</button></div>
PAGES
<footer>검토용 자동 대응입니다. 차이는 DART − 한경이며, 한경의 빈 분기는 0으로 채우지 않았습니다. 사업부·사업·부문과 공백 등을 뺀 명칭이 양쪽에서 유일하면 먼저 연결하고, 남은 행은 양쪽에서 유일하게 금액 차이가 한경 대비 1% 이내일 때만 연결합니다. 초록색은 금액 기준만 충족했다는 뜻입니다. 모든 비교 행이 대응되고 금액 기준을 충족하면 ‘행별 근접’으로 표시합니다. 명칭·매출 범위의 정답률은 별도 확인이 필요합니다.<br>한경의 하위 항목(앞에 - 표시), 구분류·지역별 구간, 세 분기 모두 비어 있는 항목은 아래 원본에만 표시합니다. 지역만 나열된 경우, 별도 기준, 판매경로 등은 직접 구성을 확인하세요. 전사액은 양쪽의 재무제표에서 따로 가져왔습니다. 한경의 전사 연결 범위는 미확인입니다. 기존 모델 선택 46건과 가중치 보완 4건을 사용했습니다.</footer></div></main>
<script>
const $=s=>document.querySelector(s),pages=Array.from(document.querySelectorAll('article')),nav=$('nav'),search=$('#q'),filter=$('#filter');let list=[],cur=pages.find(x=>x.id=='c066570');
function show(i){cur=list[i];pages.forEach(p=>p.hidden=p!==cur);$('#pos').textContent=cur?(i+1)+' / '+list.length:'검색 결과 없음';$('#prev').disabled=i<=0;$('#next').disabled=i>=list.length-1;Array.from(nav.children).forEach((b,k)=>b.classList.toggle('active',i===k));if(cur){let b=nav.children[i];nav.scrollTop+=b.getBoundingClientRect().top-nav.getBoundingClientRect().top-nav.clientHeight/2+25}window.scrollTo(0,0)}
function update(){list=pages.filter(p=>p.dataset.name.toLowerCase().includes(search.value.trim().toLowerCase())&&(!filter.value||[p.dataset.status,p.dataset.mode].includes(filter.value)));nav.replaceChildren();list.forEach((p,i)=>{let b=document.createElement('button');b.textContent=p.dataset.name;let sub=document.createElement('small');sub.textContent=p.dataset.status+' · '+p.dataset.mode;b.append(sub);b.onclick=()=>show(i);nav.append(b)});show(Math.max(0,list.indexOf(cur)))}
$('#prev').onclick=()=>show(list.indexOf(cur)-1);$('#next').onclick=()=>show(list.indexOf(cur)+1);search.oninput=filter.onchange=update;update()
</script></html>"""
page=template.replace('OPTIONS',''.join(f'<option value="{k}">{k} {v}개사</option>' for k,v in stats.items())).replace('PAGES',''.join(pages))
(out/'index.html').write_text(page,encoding='utf8')
print((out/'index.html').resolve())
