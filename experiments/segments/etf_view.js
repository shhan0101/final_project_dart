const $=s=>document.getElementById(s), esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const pct=x=>Math.abs(x)<1e-8?'0.00%':Math.abs(x)<.005?(x<0?'−':'')+'&lt;0.01%':x.toFixed(2)+'%'
const pp=x=>pct(x)+'p',won=n=>n.toLocaleString('ko-KR')+'원'
const topCodes=['445290','228810','396500'], rank=f=>topCodes.includes(f.code)?topCodes.indexOf(f.code):4
const palette=['#007f70','#436cd0','#9365be','#d6882b','#278caf','#ca6275','#649447','#715da4','#a47844','#4b807e']
let fund,stockView=false
const choose=()=>funds.find(f=>f.code===location.hash.slice(1))||funds.find(f=>f.code==='445290')
$('theme').innerHTML+=[...new Set(funds.flatMap(f=>f.targets))].sort((a,b)=>a.localeCompare(b,'ko')).map(x=>'<option>'+esc(x)+'</option>').join('')
function list(){
 let q=$('query').value.toLowerCase().replace(/\s/g,'')
 let rows=funds.filter(f=>(!$('theme').value||f.targets.includes($('theme').value))&&(f.name+f.code+f.mode+f.kind+f.targets.join('')).toLowerCase().replace(/\s/g,'').includes(q))
 rows=rows.filter(f=>(!$('mode').value||f.mode===$('mode').value)&&(!$('status').selectedIndex||!!f.missing===($('status').selectedIndex===2)))
 rows.sort((a,b)=>Number(!!a.missing)-Number(!!b.missing)||([rank(a)-rank(b),b.purity-a.purity,a.purity-b.purity,0][$('sort').selectedIndex]||a.name.localeCompare(b.name,'ko')))
 $('count').textContent=rows.length+'개 · 계산 '+rows.filter(f=>!f.missing).length+'개'
 $('list').innerHTML=rows.map(f=>'<a class="stock" aria-current="'+(fund.code===f.code)+'" href="#'+f.code+'"><span><b>'+esc(f.name)+'</b><small>'+f.code+' · '+f.mode+' · '+esc(f.targets.join(' + ')||f.kind)+'</small></span>'+(f.missing?'<small>자료 없음</small>':'<strong>'+pct(f.purity)+'</strong>')+'</a>').join('')||'<p class="foot">조건에 맞는 ETF가 없습니다.</p>'
}
function draw(){
 $('detail').hidden=!!fund.missing
 if(fund.missing){
  $('hero').innerHTML='<div class="eyebrow">'+esc(fund.code)+' · '+esc(fund.mode)+' · '+esc(fund.kind)+'</div><h1>'+esc(fund.name)+'</h1><hr><h2>테마 순도 산출 전</h2><p>편입 자료 없음 · 2026.12.14</p><p class="notes">종목별 편입 비중이 없어 순도를 계산할 수 없습니다. 목표 테마가 없는 상품은 편입 자료 확보 후 테마별 구성을 확인할 수 있습니다.</p>'
  return
 }
 const f=fund,target=f.targets.join(' + '),missing='매출 미확인',res='잔여·조정'
 let entries=Object.entries(f.parts).filter(([k,v])=>Math.abs(v)>1e-8&&k!==missing).sort((a,b)=>b[1]-a[1])
 for(let t of f.targets)if(!entries.some(([k])=>k===t))entries.push([t,0])
 let extra=[[missing,f.parts[missing]||0],[res,f.residual]]
 const color=(k,i)=>k===missing?'#9caabb':k===res?'#ccd5df':k==='기타'?'#78889c':f.targets.includes(k)?(f.targets.indexOf(k)?'#19ac99':palette[0]):palette[i%9+1]
 let slices=[...entries,...extra],total=slices.reduce((n,x)=>n+Math.max(0,x[1]),0),pos=0
 let gradient=slices.map(([k,v],i)=>{let a=pos;pos+=Math.max(0,v)*100/total;return color(k,i)+' '+a+'% '+pos+'%'}).join(',')
 let notes=['매출 미확인 '+pct(f.parts[missing]||0),'잔여·조정 '+pct(f.residual)]
 if(f.prior)notes.push('이전 매출 사용 '+pct(f.prior))
 if(f.fixed)notes.push('매출 없는 금융사 고정 '+pct(f.fixed))
 $('hero').innerHTML='<div class="eyebrow">'+f.code+'　·　편입 '+f.stocks.length+'종목　·　2026.12.14</div><div class="title"><h1>'+esc(f.name)+'</h1></div><div class="score"><div class="metric"><b>'+esc(target)+' 테마 순도</b><div class="num">'+pct(f.purity)+'</div><small>ETF 전체 자산 기준</small></div><div class="meter" style="background:conic-gradient('+gradient+')"><div class="hole"><small>구성 테마</small><b>'+entries.filter(x=>x[1]).length+'개</b></div></div><div class="legend">'+entries.slice(0,5).map(([k,v],i)=>'<div class="flex"><i class="dot" style="background:'+color(k,i)+'"></i>'+esc(k)+'<b class="push">'+pct(v)+'</b></div>').join('')+'</div></div><div class="notes">'+notes.join('　·　')+(f.residual<0?'　·　주식 편입 비중 100% 초과':'')+'</div>'
 $('hero').querySelector('.eyebrow').textContent+=' · '+f.mode
 $('heading').textContent=stockView?'종목별 기여도':'전체 테마 구성'
 $('byStock').className=stockView?'on':''
 $('byTheme').className=stockView?'':'on'
 const groups=new Map()
 function line(key,name,amount,desc){
  if(!groups.has(key))groups.set(key,[])
  groups.get(key).push([name,amount,desc])
 }
 const stocks=f.stocks.map(([code,name,w])=>{
  const c=companies[code],period=c.period?c.period+' '+c.basis:'매출표 없음'
  let score=0
  function add(k,label,v,why){
   if(f.targets.includes(k))score+=v
   line(stockView?code:k,(stockView?k:name)+' · '+label,v,period+'　|　종목 비중 '+pct(w).replace('&lt;','<')+'\n'+why)
  }
  if(c.den>0){
   for(const [label,amount,k,rel,why] of c.rows)add(k,label,w*amount/c.den,won(amount)+' ÷ '+won(c.den)+'　·　'+({direct:'직접',partial:'혼합',unknown:'기타'}[rel]||rel)+'\n'+why)
   let gap=w*(1-c.total/c.den)
   if(gap>1e-8)add(missing,'사업부 매출 차이',gap,'전사 매출 '+won(c.rev)+'　·　사업부 합계 '+won(c.total))
  }else if(c.fixed==='금융')add('금융','회사 단위 고정',w,'사업부 매출이 없어 금융업 분류 규칙을 적용했습니다.')
  else add(missing,'매출 자료 부족',w,'확인 가능한 사업부 매출이 없습니다.')
  return [code,score,name,w]
 })
 line(res,'비주식 및 조정분',f.residual,'100%에서 전체 주식 편입 비중을 뺀 값입니다.')
 const data=stockView?stocks:slices
 $('rows').innerHTML='<div class="tr head"><span>'+(stockView?'종목 · 편입 비중':'테마')+'</span><span class="push">'+(stockView?'순도 기여도':'전체 자산 비중')+'</span></div>'+data.map(([k,v,name,w],i)=>{
 let children=(groups.get(k)||[]).sort((a,b)=>b[1]-a[1])
 return '<button class="tr" aria-expanded="false"><span>'+esc(name||k)+(stockView?'<small style="display:block">'+pct(w)+'</small>':f.targets.includes(k)?' <small class="pill">목표</small>':'')+'</span><span class="bar"><i style="background:'+(stockView?palette[0]:color(k,i))+';width:'+Math.min(100,Math.abs(v))+'%"></i></span><span class="pct">'+(stockView?pp(v):pct(v))+'</span><span class="chev">＋</span></button><div class="sub" hidden>'+(children.map(([n,a,why])=>'<details><summary><b>'+pp(a)+'</b>'+esc(n)+'</summary><div class="reason">'+esc(why)+'</div></details>').join('')||'<p class="foot">해당 매출이 없습니다.</p>')+'</div>'
 }).join('')+'<div class="foot">행을 펼치면 사업부별 기여도와 판정 근거를 볼 수 있습니다. 음수는 원자료의 차감액이며 원형 그래프에는 양수만 표시합니다.</div>'
}
$('rows').onclick=e=>{const b=e.target.closest('button');if(!b)return;const p=b.nextElementSibling;p.hidden=!p.hidden;b.setAttribute('aria-expanded',!p.hidden);b.lastElementChild.textContent=p.hidden?'＋':'−'}
$('mode').onchange=$('status').onchange=$('query').oninput=$('sort').onchange=$('theme').onchange=list
$('byStock').onclick=()=>{stockView=true;draw()}
$('byTheme').onclick=()=>{stockView=false;draw()}
$('help').onclick=()=>$('info').showModal()
const sidebar=document.querySelector('aside')
function toggle(show){sidebar.classList.toggle('show',show);$('mobile').textContent=show?'목록 닫기 ▴':'목록 열기 ▾'}
$('mobile').onclick=()=>toggle(!sidebar.classList.contains('show'))
$('list').onclick=e=>{if(e.target.closest('a'))toggle(false)}
function start(){fund=choose();list();draw();window.scrollTo(0,0)}
window.onhashchange=start
start()