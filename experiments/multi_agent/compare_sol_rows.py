from pathlib import Path
import csv,json
import sys
from collections import defaultdict,Counter
from html import escape
d=Path(__file__).resolve().parents[2]/'outputs'/'period10_1225'
model='luna' if '--luna' in sys.argv else 'sol'
metrics={}
for row in csv.reader((d/f'q3-33-{model}.csv').open(encoding='utf-8-sig')):
 if row[2] in ('기존 3차 포함','신규'):
  metrics.setdefault(row[0],[]).append([row[5],int(row[9]),row[10],row[1]])
src=list(csv.reader((d/f'q3-33-{model}-items.csv').open(encoding='utf-8-sig')))[1:]
companies={}
for name,code,ver,no,kind,parent,item,value,t,c in src:
 companies.setdefault(name,[[],[]])[int(ver=='신규')].append([kind,parent,item,int(value) if value else None,' '.join([t,c]).strip()])
def keyed(rows):
 seen=Counter()
 result={}
 for row in rows:
  key=tuple(''.join(v.split()) for v in row[:3])
  seen[key]+=1
  result[key+(seen[key],)]=row
 return result
data={}
with (d/f'q3-{model}-side.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow('회사 구분 상위명 기존항목 기존원 신규항목 신규원 차이원 비교 기존근거 신규근거'.split())
 for name,(one,two) in companies.items():
  a,b=keyed(one),keyed(two)
  keys=list(dict.fromkeys([*a,*b]))
  order=[]
  for k in keys:
   if k[1]:continue
   order.append(k)
   if k[0]=='사업부':order.extend(j for j in keys if j[1]==k[2] and j not in order)
  order.extend(k for k in keys if k not in order)
  assert len(order)==len(keys)
  rows=data[name]=[]
  for k in order:
   x,y=a.get(k),b.get(k)
   kind,parent,item=(x or y)[:3]
   v=x[3] if x else None
   u=y[3] if y else None
   delta=u-v if u!=None and v!=None else None
   state='신규만' if not x else '기존만' if not y else '금액 차이' if delta else '동일'
   row=[kind,parent,x[2] if x else '',v,y[2] if y else '',u,delta,state,x[4] if x else '',y[4] if y else '']
   rows.append(row)
   w.writerow([name,*row])
assert len(data)==33 and sum(bool(r[2])+bool(r[4]) for rows in data.values() for r in rows)==len(src)
page="""<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>33개사 | 매출 항목 대조표</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f8;color:#17354c;font:14px/1.5 system-ui;font-variant-numeric:tabular-nums}main{max-width:1240px;margin:auto;padding:3vw}header{background:#12344a;color:white;padding:24px;border-radius:16px}h1{margin:5px 0;font-size:26px}header span{color:#8ce6cb}a{color:#096755;font-weight:bold}nav{display:flex;gap:14px;flex-wrap:wrap;align-items:center;padding:14px 0}select,button{background:white;color:#134260;padding:8px;border:1px solid #bdcbd8;border-radius:8px}button,select{cursor:pointer}section{background:white;border-radius:12px;overflow:auto;max-height:68vh}table{border-collapse:separate;border-spacing:0;min-width:810px;width:100%}th,td{padding:10px;text-align:right;border-bottom:1px solid #e3e9ef}th{position:sticky;top:0;background:#e5edf5}th:nth-child(4),th:nth-child(5){background:#cff2e7;color:#046757}td:nth-child(2),td:nth-child(4),th:nth-child(2),th:nth-child(4),td:first-child,th:first-child{text-align:left}td:nth-child(4),td:nth-child(6){border-left:1px solid #e2ebef}td:first-child,td:last-child{white-space:nowrap}small{display:block;color:#61778a}.total{background:#e8f3f6;font-weight:bold}.main{background:#f6f8fb;font-weight:bold}.diff{color:#ac4613;background:#fff1db;font-weight:600}tr:hover td{background:#fef7e5}p{color:#4c6579}h2{font-size:19px;margin:8px 0}td:nth-child(3),td:nth-child(5),td:nth-child(6){white-space:nowrap}
</style><main><header><span>2026년 1~9월 누적　 /　 33개사</span><h1>매출 항목 대조표</h1>기존 파이프라인과 사업부 우선 멀티에이전트 · Sol 오케스트레이터 + Luna 검색·추출</header>
<nav><select id="firm" aria-label="기업"></select><button id="prev">‹ 이전</button><button id="next">다음 ›</button><select id="unit" aria-label="금액 단위"><option value="100000000">억원</option><option value="1">원</option></select><label><input id="diff" type=checkbox> 차이만 보기</label><label><input id="ref" type=checkbox> 표·셀 근거</label><a href="q3-sol-side.csv" download>전체 CSV ↓</a><a href="q3-33-sol.html">비용·탐색 이력</a></nav>
<h2 id="title"></h2><div id="metrics" style="margin:10px 0 18px"></div><section><table><thead><tr><th>구분</th><th>기존 항목</th><th>기존 금액</th><th>멀티 항목</th><th>멀티 금액</th><th>멀티 − 기존</th><th>비교</th></tr></thead><tbody></tbody></table></section>
<p>구분·상위 사업부·항목명이 같은 행을 맞췄습니다. 공백은 무시합니다. 한쪽에만 표시된 행은 명칭이나 분류 구조가 다를 수도 있습니다. 대시는 0원이 아닙니다. 차이는 원 단위로 계산하며 행 비교는 기존 3차 구성비 추정을 제외하며 비용은 3차 포함입니다.</p></main>
<script>
const data=DATA,metrics=METRICS;
const names=Object.keys(data), $=id=>document.getElementById(id), firm=$('firm');
for(const n of names)firm.add(new Option(n,n));
firm.value=names.includes(decodeURIComponent(location.hash.slice(1)))?decodeURIComponent(location.hash.slice(1)):'삼성전자';
function render(){
const name=firm.value, rows=data[name], scale=Number($('unit').value), body=document.querySelector('tbody');
const money=v=>v===null?'—':(v/scale).toLocaleString('ko-KR',{minimumFractionDigits:scale===1?0:2,maximumFractionDigits:scale===1?0:2});
body.replaceChildren();document.querySelector('section').scrollTop=0;
$('title').textContent=name+'　·　'+rows.filter(r=>r[7]!=='동일').length+'개 행 차이　 /　'+(scale===1?'원':'억원');
$('metrics').textContent=metrics[name].map(([result,tokens,cost],i)=>(i?'Sol + Luna':'기존')+'　'+result+' · '+tokens.toLocaleString()+' 토큰 · $'+Number(cost).toFixed(6)).join('　　 /　　 ');
for(const [kind,parent,a,v,b,u,delta,state,ra,rb] of rows){
if($('diff').checked&&state==='동일')continue;
const tr=body.insertRow();tr.className=kind==='전사'?'total':kind==='사업부'?'main':'';
const cell=(t,s)=>{const c=tr.insertCell();c.textContent=t||'—';if(s){let h=document.createElement('small');h.textContent=s;c.append(h)}return c};
cell(kind,parent);cell(a,$('ref').checked&&ra);cell(money(v));cell(b,$('ref').checked&&rb);cell(money(u));cell(delta===null?'—':(delta>0?'+':'')+money(delta));cell(state);
if(state!=='동일')tr.cells[6].className='diff';if(delta)tr.cells[5].className='diff'
}
if(!body.rows.length){let c=body.insertRow().insertCell();c.colSpan=7;c.textContent='모든 행이 일치합니다.'}
}
for(const el of document.querySelectorAll('select,input'))el.onchange=render;
for(const [id,k] of [['prev',-1],['next',1]])$(id).onclick=()=>{firm.selectedIndex=(firm.selectedIndex+names.length+k)%names.length;render()};render()
</script></html>""".replace('METRICS',json.dumps(metrics)).replace('DATA',json.dumps(data,ensure_ascii=False).replace('</','<\\/'))
if model=='luna':
 page=page.replace('q3-sol-side.csv','q3-luna-side.csv').replace('q3-33-sol.html','q3-33-luna.html')
 page=page.replace('Sol 오케스트레이터 + Luna 검색·추출','Luna 오케스트레이터 및 검색·추출').replace('Sol + Luna','Luna')
(d/f'q3-{model}-side.html').write_text(page,encoding='utf8')
print(len(src),sum(map(len,data.values())),max(abs(r[3] or 0) for rows in data.values() for r in rows))
