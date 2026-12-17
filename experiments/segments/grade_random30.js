const storageKey='grade-__DIGEST__'
let votes={},stored=true
try{votes=JSON.parse(localStorage.getItem(storageKey)||'{}')}catch{stored=false}
const css=document.createElement('style')
css.textContent='section{grid-template-columns:repeat(2,minmax(0,1fr))}section article .scroll{max-height:46vh}#grade{display:flex;gap:5px;flex-wrap:wrap}#grade button{flex:1;padding:8px 3px;font-weight:bold}#grade button[aria-pressed=true]{outline:2px solid currentColor}#yes{background:#d9f6e9;color:#04644b}#no{background:#ffe7e1;color:#a32617}#score{font-size:13px}#score strong{font-size:17px}#csv{color:#18304e}#raw{margin-top:14px}.tiny{font-size:12px;color:#546c80}.normal td:first-child{white-space:normal}.normal td:nth-child(2){text-align:right;white-space:nowrap}.normal td:last-child{white-space:normal;overflow-wrap:anywhere;font-size:11px;color:#63809a}#gradeBox{background:white;padding:10px;border-radius:9px;border:1px solid #cfdae5}#summary{width:min(1180px,97vw)}@media(max-width:780px),(max-height:460px){#gradeBox{grid-column:1/-1;display:flex;gap:8px;align-items:center;padding:4px}#grade{flex:1}#score{font-size:11px}#score strong{font-size:12px}section{grid-template-columns:1fr}}'
document.head.append(css)
$('controls').insertAdjacentHTML('afterend','<div id="gradeBox"><div id="score" aria-live="polite"></div><div id="grade"><button id="yes">정답</button><button id="no">오류</button><button id="clear">취소</button></div></div>')
$('stats').insertAdjacentHTML('afterend','<button id="csv">채점 CSV 저장</button>')
$('summary').querySelector('thead tr').insertAdjacentHTML('beforeend','<th>내 채점</th>')
const verdict=x=>votes[x.code]||'미채점'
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
 sec.insertAdjacentHTML('beforebegin','<p class="tiny">최종 선택 표의 사업 구분이 적절한지 채점하세요. 아래에서 원본을 확인할 수 있습니다. 미채점은 정답률에서 제외됩니다.</p>')
}
$('company').onchange=()=>show()
$('csv').onclick=()=>{
 const items=[['종목코드','기업명','1차 표','최종 표','사업부 확인','금액 검산','한경 사업부 행','내 채점'],...rows.map(x=>[x.code,x.company,x.original_table,x.table,labels[x.status],x.checked?'합계 후보':'전사만',x.ref.rows.length?'있음':'없음',verdict(x)])]
 const csv=items.map(a=>a.map(s=>'"'+String(s).replaceAll('"','""')+'"').join(',')).join('\r\n')
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));a.download='사업부_30개사_채점.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
show()
