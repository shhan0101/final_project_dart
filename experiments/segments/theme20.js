const colors=['#215ea7','#097363','#8252a1','#9b4f24','#31518c','#a24066','#446117'];
function chip(t,forced=false){
 let color=forced?'#9d4807':t==='기타'?'#51647a':colors[Array.from(t).reduce((v,c)=>v+c.charCodeAt(0),0)%colors.length];
 return '<em class="theme" style="color:'+color+';background:'+color+'13">'+esc(forced?'기타 · 강제 배정':t)+'</em>'
}
function tags(parts){return [...new Map(parts.map(x=>[x.t+x.m.startsWith('강제'),chip(x.t,x.m==='강제 기타')])).values()].join('')}
function themePanel(d){
 const groups=Object.entries(d.themes),all=groups.flatMap(x=>x[1]),forced=all.filter(x=>x.m==='강제 기타');
 let msg=d.c==='001040'?'한경 비교는 조정 전 매출, 테마 분류는 순매출 기준입니다. 물류·신유통 세부 합계는 순매출보다 0.96% 큽니다.':d.c==='035420'?'광고·서비스 등 세부 금액은 IR 1~3분기 합계입니다.':d.c==='033250'||d.c==='002390'?'지역별 행을 제외하고 새 공시 항목에 맞춰 테마를 보정했습니다.':!d.n?'사업부별 표가 없어 기존 분류를 참고용으로 표시합니다.':'금액은 각 분류 행의 원본 기준입니다. 조정액은 별도로 확인하세요.';
 $('themes').innerHTML='<div class="top"><h2>테마 매칭 <small>'+new Set(all.map(r=>r.t)).size+'개 테마</small></h2><button id=showall>'+(expanded?'세부 결과 접기':'세부 매출 · 근거 보기')+'</button></div><div class=chips>'+tags(all)+'</div><div class=explain>'+esc(msg)+(forced.length?' <strong>강제 기타 '+forced.length+'행 · '+fmt(forced.reduce((s,x)=>s+x.v,0))+$('unit').selectedOptions[0].text+'</strong>':'')+'</div>';
 $('showall').onclick=()=>{expanded=!expanded;update()};
}
function breakdown(name,parts){
 return '<div class="parts"><strong>'+esc(name)+' · 테마 매칭 근거</strong>'+parts.map(x=>'<div class="part"><div>'+esc(x.label)+'<small>'+esc(x.ref)+' · '+esc(x.m)+'</small></div><b>'+fmt(x.v)+'</b><div>'+chip(x.t,x.m==='강제 기타')+'</div><div>'+esc(x.why)+'</div></div>').join('')+'</div>'
}
let expanded=false;
$('themefile').href='data:text/csv;charset=utf-8;base64,__THEMEFILE__';
