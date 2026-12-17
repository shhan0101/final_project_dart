const storageKey='grade-__DIGEST__'
let votes={},stored=true
try{votes=JSON.parse(localStorage.getItem(storageKey)||'{}')}catch{stored=false}
const css=document.createElement('style')
css.textContent='section{grid-template-columns:repeat(2,minmax(0,1fr))}section article .scroll{max-height:46vh}#grade{display:flex;gap:5px;flex-wrap:wrap}#grade button{flex:1;padding:8px 3px;font-weight:bold}#grade button[aria-pressed=true]{outline:2px solid currentColor}#yes{background:#d9f6e9;color:#04644b}#no{background:#ffe7e1;color:#a32617}#score{font-size:13px}#score strong{font-size:17px}#csv{color:#18304e}#raw{margin-top:14px}.tiny{font-size:12px;color:#546c80}.normal td:first-child{white-space:normal}.normal td:nth-child(2){text-align:right;white-space:nowrap}.normal td:last-child{white-space:normal;overflow-wrap:anywhere;font-size:11px;color:#63809a}#gradeBox{background:white;padding:10px;border-radius:9px;border:1px solid #cfdae5}#summary{width:min(1180px,97vw)}@media(max-width:780px),(max-height:460px){#gradeBox{grid-column:1/-1;display:flex;gap:8px;align-items:center;padding:4px}#grade{flex:1}#score{font-size:11px}#score strong{font-size:12px}section{grid-template-columns:1fr}}'
css.textContent+=`
header{padding:9px 1.3vw;gap:7px}
.workspace{padding:12px 1.3vw;gap:12px;grid-template-columns:218px minmax(0,1fr)}
aside{height:calc(100dvh - 85px);gap:6px}
section{margin:9px 0;gap:10px}
article{padding:11px}
article p{margin:6px 0}
section article .scroll{max-height:none;overflow:auto}
article select{max-width:100%}
#app>.bar:nth-child(2){display:none}
#app>.run{margin:5px 0}
.normal td:first-child,.ref td:nth-child(2){overflow-wrap:anywhere}
.normal td:nth-child(2),.ref td:last-child{white-space:normal;overflow-wrap:anywhere}
#raw{scroll-margin-top:10px}
#summary{max-height:94dvh;padding:12px}
#summary .scroll{max-height:calc(94dvh - 160px)}
@media(max-width:1060px){
 header{font-size:0}header b{font-size:15px}header span{display:none}
 #overview,#csv{font-size:12px;padding:4px 7px}#csv{margin-left:auto}
 .workspace{grid-template-columns:186px minmax(0,1fr)}
 aside{height:calc(100dvh - 74px)}
 #controls button{min-width:60px;font-size:12px}
 #grade button,#score{font-size:12px}
 #score strong{font-size:14px}
}
@media(max-width:940px),(max-height:580px){
 .workspace{display:block;padding:0 9px 10px}
 aside{position:sticky;height:auto;top:0;z-index:2;background:#f3f5f8;padding:5px 0;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr) minmax(0,1.2fr);gap:5px}
 aside>*{min-width:0}
 nav{display:none}#company{display:block;grid-column:auto}
 #controls{grid-row:2;grid-column:1}
 #gradeBox{grid-column:2/4;grid-row:2;display:flex;gap:5px;align-items:center;padding:2px 5px}
 #grade{flex:1}#score,#score strong{font-size:11px}
 aside input,aside select,#controls button,#grade button{padding:5px 3px;font-size:12px}
 #app>.bar{gap:5px}h1{font-size:18px}h2{font-size:14px}
 .mark,a.end{font-size:12px;padding:3px 5px}
 section{grid-template-columns:repeat(2,minmax(0,1fr))}
 article{padding:8px}article .bar{gap:5px}
 table{font-size:12px}th,td{padding:5px 4px}
 #axis{font-size:12px;padding:3px}
 #raw{scroll-margin-top:95px}
}
@media(max-width:610px){
 section{grid-template-columns:minmax(0,1fr)}
 aside{grid-template-columns:1fr 1fr}
 #controls{grid-column:1;grid-row:1}#company{grid-column:2;grid-row:1}
 #gradeBox{grid-column:1/-1;grid-row:3}
 #controls button{min-width:0}#idx{font-size:11px}
 #raw{scroll-margin-top:135px}
 header b{font-size:13px}
 #summary .scroll{max-height:55dvh}
}
@media(max-height:480px){aside{position:static}#raw{scroll-margin-top:5px}}
`
document.head.append(css)
$('controls').insertAdjacentHTML('afterend','<div id="gradeBox"><div id="score" aria-live="polite"></div><div id="grade"><button id="yes">정답</button><button id="no">오류</button><button id="clear">취소</button></div></div>')
$('stats').insertAdjacentHTML('afterend','<button id="csv">채점 CSV 저장</button>')
$('summary').querySelector('thead tr').insertAdjacentHTML('beforeend','<th>내 채점</th>')
const verdict=x=>votes[x.code]||'미채점'
if(rows[0].state){
 labels.forced='최종 강제 선택'
 $('filter').add(new Option('이전 대비 변경 · '+rows.filter(x=>x.changed).length+'개사','changed'))
 $('counts').textContent+=' · 최종 강제 선택 '+rows.filter(x=>x.state.force_mode).length+'건'
 $('summary').querySelector('thead th:nth-child(4)').textContent='이전 실행'
 Array.from($('grid').rows).forEach((tr,i)=>{
   tr.cells[3].textContent=rows[i].previousTable
   if(rows[i].changed)tr.cells[4].className='warn'
 })
}
function refresh(){
 const correct=rows.filter(x=>verdict(x)==='정답').length
 const wrong=rows.filter(x=>verdict(x)==='오류').length,n=correct+wrong
 const score=n?(100*correct/n).toFixed(1)+'%':'—'
 $('score').innerHTML='<strong>정답률 '+score+'</strong> · '+n+'/30 채점<br>정답 '+correct+' · 오류 '+wrong+' · 남음 '+(30-n)+(stored?'':'<br>저장 불가 · CSV 저장 권장')
 $('stats').textContent='정답률 '+score+'  ·  '+n+'/30 채점  ·  '+(stored?'이 브라우저에 자동 저장':'임시 저장')
 for(const [id,v] of [['yes','정답'],['no','오류'],['clear','미채점']]){
  $(id).disabled=!r;$(id).setAttribute('aria-pressed',!!r&&v!=='미채점'&&verdict(r)===v)
 }
 Array.from($('list').children).forEach((b,i)=>{
  const x=list[i];b.querySelector('small').textContent=x.code+' · '+x.table+' · '+verdict(x)+(x.ref.rows.length?'':' · 전사만')
 })
 Array.from($('grid').rows).forEach((tr,i)=>tr.lastElementChild.querySelector('select').value=verdict(rows[i]))
}
function vote(x,value){
 if(!x)return
 if(value==='미채점')delete votes[x.code];else votes[x.code]=value
 try{localStorage.setItem(storageKey,JSON.stringify(votes));stored=true}catch{stored=false}
 refresh()
}
Array.from($('grid').rows).forEach((tr,i)=>{
 const select=document.createElement('select')
 for(const v of ['미채점','정답','오류'])select.add(new Option(v,v))
 select.onchange=()=>vote(rows[i],select.value)
 tr.insertCell().append(select)
})
$('yes').onclick=()=>vote(r,'정답')
$('no').onclick=()=>vote(r,'오류')
$('clear').onclick=()=>vote(r,'미채점')
const originalShow=show
show=function(){
 originalShow()
 refresh()
 if(!r)return
 const sec=$('app').querySelector('section'),raw=sec.firstElementChild
 if(r.state){
   const info=document.createElement('p')
   info.className='run tiny'
   info.textContent='이전 실행 '+r.previousTable+' → 이번 실행 '+r.table+' · 재선택 '+r.state.reselect_count+'회 · 최종 강제 선택 '+(r.state.force_mode?'있음':'없음')
   if(r.changed){
     info.className='run mark warn'
     const button=document.createElement('button')
     button.textContent='이전 원표 보기'
     button.onclick=()=>{$('pick').value=r.previousNumber;view();raw.scrollIntoView()}
     info.append(' ',button)
   }
   sec.before(info)
 }
 raw.id='raw';sec.after(raw)
 const display=document.createElement('article')
 display.innerHTML='<div class="bar"><h2>DART 사업별 매출</h2><select id="axis"></select></div><p>전사 '+money(r.total)+' 백만원</p><div id="lines"></div>'
 sec.prepend(display)
 if(!r.ref.rows.length)sec.lastElementChild.querySelector('h2').insertAdjacentHTML('afterend','<p class="mark warn">한경 사업부 자료 없음 · 전사 매출만 제공</p>')
 const axis=$('axis')
 r.summary.forEach(([label,items],i)=>axis.add(new Option(label,i)))
 function paint(){
  const items=r.summary[axis.selectedIndex]?.[1]||[]
  $('lines').innerHTML='<div class="scroll"><table class="normal"><thead><tr><th>원문 항목</th><th>누적 · 백만원</th><th>근거 셀</th></tr></thead><tbody>'+items.map(([name,n,cell])=>'<tr><td>'+esc(name)+'</td><td>'+money(n)+'</td><td>'+esc(cell)+'</td></tr>').join('')+'</tbody></table></div><p class="tiny">'+(r.checked?'표시용 코드 집계 · 같은 이름을 합산했습니다. 여러 해석이 있으면 위 목록에서 전환하세요.':'전사액만 확인 · 원문 열을 표시했습니다. 소계와 합계가 섞여 있으므로 행을 더하지 마세요.')+'</p>'
 }
 axis.onchange=paint;paint()
 raw.insertAdjacentHTML('afterend','<p class="tiny">최종 선택 표의 사업 구분을 채점하세요. 미채점은 정답률에서 제외됩니다.</p>')
}
$('company').onchange=()=>show()
$('csv').onclick=()=>{
 const items=[['종목코드','기업명','1차 표','최종 표','사업부 확인','금액 검산','한경 사업부 행','내 채점'],...rows.map(x=>[x.code,x.company,x.original_table,x.table,labels[x.status],x.checked?'합계 후보':'전사만',x.ref.rows.length?'있음':'없음',verdict(x)])]
 const csv=items.map(a=>a.map(s=>'"'+String(s).replaceAll('"','""')+'"').join(',')).join('\r\n')
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));a.download='사업부_30개사_채점.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
show()
