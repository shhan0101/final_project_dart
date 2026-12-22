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
def cumulative(row):
 values=[won(v) for v in row[1:4]]
 return sum(values) if len(values)==3 and None not in values else None
pages=[]
stats=collections.Counter()
def line(n,v,kind='',source=''):
 return f'<div class="line {kind}" title="{esc(source)}"><div>{esc(n)}</div><b>{money(v)}</b></div>'
for rec in rs:
 c=rec['code'];r=meta[c];res=rec['result'];g=res['selected'];s=r['statement'];q=data[c]['rows']
 assert [str(v)[:7] for v in q[6][1:4]]==['2026-03','2026-06','2026-09'] and '백만원' in q[6][0] and q[8][0] in ('매출액','영업수익')
 assert q[10][0] in ('사업부별 매출액','매출총이익')
 stop=next(i for i,x in enumerate(q) if x[0]=='매출총이익')
 right='';available=False
 for i,x in enumerate(q[11:stop],12):
  n=str(x[0] or '').strip();v=cumulative(x)
  if v is None and n.startswith('('):
   if not any(any(won(y) is not None for y in u[1:4]) for u in q[i:next((j for j in range(i,stop) if str(q[j][0]).startswith('(')),stop)]):continue
   right+=f'<div class="group">{esc(n)}</div>'
  elif any(won(y) is not None for y in x[1:4]):
   right+=line(n,v,'sub' if n.startswith('- ') else '',f'FS-Q BD{i}:BF{i}')
   available |= v is not None
 assert g['rows'] and sum(x['won'] for x in g['rows'])==s['TQA']+g['gap']
 left=''.join(line(x['name'],x['won'],'',g['table']+' '+x['cell']) for x in g['rows'])
 status='양쪽 누적 자료 있음' if available else '한경 누적 자료 부족'
 stats[status]+=1
 name=esc(r['name']);method='가중치 보완' if res.get('source') else '모델 선택'
 total=cumulative(q[8])
 diff=money(s['TQA']-total) if total is not None else '—'
 link='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='
 page=f"""<article id="c{c}" data-name="{name} {c}" data-status="{status}" data-mode="{method}" hidden>
 <h2>{name} <span>{c} · {method} · 후보 {res['number']}</span></h2>
 <p>전사 차이　<b>{diff}</b> 백만 원　 · 　DART − 한경</p>
 <div class="pair"><div class="panel"><h3>DART　{esc(s['scope'])}</h3>
 <div class="hint"><a href="{link}{r['receipt']}" target="_blank">3분기 {g['table']}</a> · {g['source']}</div>
 {line('전사 매출',s['TQA'],'total')}<div class="label">사업부 매출　·　1~9월 누적</div>
 {left}</div>
 <div class="panel hk"><h3>한경　FS-Q</h3><div class="hint">1·2·3분기 합계 · BD~BF열</div>
 {line('전사 매출',total,'total')}<div class="label">사업부 매출　·　1~9월 누적</div>
 {right or '<p>한경에 1~9월 누적 사업부 자료가 없습니다.</p>'}</div></div></article>"""
 pages.append(page)
print(stats)
template="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>3분기 누적 매출 비교 | 50개사</title>
<style>*{box-sizing:border-box}body{margin:0;background:#f4f6fa;color:#182f46;font:14px/1.55 'Malgun Gothic',sans-serif;font-variant-numeric:tabular-nums}header{background:#11304b;color:white;padding:17px 3%;font-size:19px;font-weight:bold}header span{color:#bdd7ed}span{font-size:13px;color:#526c84;font-weight:normal;margin-left:10px}main{display:grid;grid-template-columns:248px minmax(0,1fr);gap:22px;margin:20px auto;width:95%;max-width:1550px}aside{position:sticky;top:10px;height:calc(100vh - 105px);display:flex;flex-direction:column}input,select,button{background:white;border:1px solid #d5dfe7;color:inherit;border-radius:7px;padding:10px;font:inherit;cursor:pointer}input,select{margin-bottom:6px}nav{overflow:auto}nav button{display:block;width:100%;text-align:left;margin:4px 0;padding:8px 11px}button.active{background:#d9f3ee;color:#00594e;border-color:#47a796}small{display:block;color:#59728a;font-size:12px}article,footer{border:1px solid #dde4ec;border-radius:12px;padding:20px;background:white}h2,h3,p{margin:0 0 10px}h2{font-size:24px}h3{margin-top:22px}p,footer{color:#52677e}section{display:grid;grid-template-columns:repeat(4,1fr);gap:7px}section div{background:#f0f5fa;border-radius:8px;padding:12px}strong{font-size:17px}table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:right;padding:10px;border-bottom:1px solid #e3eaf0;white-space:nowrap}th{background:#edf3f8}td:first-child,th:first-child,article>div td:nth-child(3),article>div th:nth-child(3){text-align:left;white-space:normal;min-width:100px}tr:hover{background:#f2fbfa}.scroll{overflow:auto}.ok,.dart{color:#007668}.warn{color:#a64f10}.dart{float:right}summary{cursor:pointer;padding:14px 0;font-weight:bold}footer{margin-top:12px;font-size:13px}#controls{display:flex;align-items:center;justify-content:space-between;margin-bottom:10px}@media(max-width:980px){section{grid-template-columns:repeat(2,1fr)}main{grid-template-columns:205px minmax(0,1fr);gap:8px}article{padding:10px}}@media(max-width:680px){main{display:block}aside{position:static;height:235px}}.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.panel{border:1px solid #d8e2eb;border-radius:10px;overflow:hidden}.panel h3,.hint{background:#173f63;color:white;margin:0;padding:11px 15px 0}.hk h3,.hk .hint{background:#07655b}.hint{padding:5px 15px 12px;font-size:12px}.hint a{color:white}.line{display:flex;justify-content:space-between;gap:8px;padding:12px;border-bottom:1px solid #e8eff4;align-items:center;overflow-wrap:anywhere}.line b{white-space:nowrap}.line:hover{background:#fff3cf}.total{background:#eef5fc;font-size:16px}.hk .total{background:#e5f6f2}.label,.group,.panel p{padding:10px 12px;color:#486379;font-size:12px}.group{background:#f4f6f9}.sub{font-size:13px;color:#607487;padding-left:22px}.pair{min-width:550px}article{overflow:auto}@media(max-width:1100px){.line{flex-wrap:wrap;font-size:13px;padding:9px}} </style>
<header>1차 사업부 매출 검토 <span>2026년 3분기 누적 (1~9월) 　DART × 한경 　단위 백만 원</span></header>
<main><aside><input id="q" placeholder="회사명 또는 종목코드"><select id="filter"><option value="">전체 50개사</option>OPTIONS<option>가중치 보완</option></select><nav></nav></aside><div>
<div id="controls"><button id="prev">← 이전</button><b id="pos"></b><button id="next">다음 →</button></div>
PAGES
<footer>두 자료의 원래 순서가 달라 같은 줄이 같은 사업부를 뜻하지 않을 수 있습니다. DART는 3분기 보고서의 전사 누적액과 1차 선택 표의 누적액입니다. 한경은 각 행의 1·2·3분기 금액을 합산합니다. 일부 분기가 비어 있으면 —로 표시하고 세 분기 모두 비어 있는 항목은 생략합니다. 하위 항목과 지역별 구분은 중복 합산하지 마세요. 금액에 마우스를 올리면 셀 주소가 표시됩니다.</footer></div></main>
<script>
const $=s=>document.querySelector(s),pages=Array.from(document.querySelectorAll('article')),nav=$('nav'),search=$('#q'),filter=$('#filter');let list=[],cur=pages.find(x=>x.id=='c066570');
function show(i){cur=list[i];pages.forEach(p=>p.hidden=p!==cur);$('#pos').textContent=cur?(i+1)+' / '+list.length:'검색 결과 없음';$('#prev').disabled=i<=0;$('#next').disabled=i>=list.length-1;Array.from(nav.children).forEach((b,k)=>b.classList.toggle('active',i===k));if(cur){let b=nav.children[i];nav.scrollTop+=b.getBoundingClientRect().top-nav.getBoundingClientRect().top-nav.clientHeight/2+25}window.scrollTo(0,0)}
function update(){list=pages.filter(p=>p.dataset.name.toLowerCase().includes(search.value.trim().toLowerCase())&&(!filter.value||[p.dataset.status,p.dataset.mode].includes(filter.value)));nav.replaceChildren();list.forEach((p,i)=>{let b=document.createElement('button');b.textContent=p.dataset.name;let sub=document.createElement('small');sub.textContent=p.dataset.status+' · '+p.dataset.mode;b.append(sub);b.onclick=()=>show(i);nav.append(b)});show(Math.max(0,list.indexOf(cur)))}
$('#prev').onclick=()=>show(list.indexOf(cur)-1);$('#next').onclick=()=>show(list.indexOf(cur)+1);search.oninput=filter.onchange=update;update()
</script></html>"""
page=template.replace('OPTIONS',''.join(f'<option value="{k}">{k} {v}개사</option>' for k,v in stats.items())).replace('PAGES',''.join(pages))
(out/'september.html').write_text(page,encoding='utf8')
print((out/'september.html').resolve())
