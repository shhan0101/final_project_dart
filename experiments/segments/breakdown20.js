function breakdown(name,parts){
 const unit=$('unit').selectedOptions[0].text;
 const total=parts.reduce((a,r)=>a+r.v,0);
 const rows=parts.map(x=>{
 const forced=x.m==='강제 기타';
 const hint=forced?'세부 금액 분리 불가':x.ref==='T32:R3C2'&&active.c==='001040'?'대표 테마 적용':x.m;
 return '<tr class="part'+(forced?' fallback':'')+'"><th scope=row>'+esc(x.label)+'<small>'+esc(x.ref)+'</small></th><td>'+chip(x.t,forced)+'<small>'+esc(hint)+'</small></td><td class=money>'+fmt(x.v)+'</td><td class=why>'+esc(x.why)+'</td></tr>'
 }).join('');
 const foot=parts.length>1?'<tfoot><tr><th colspan=2>세부 매출 소계</th><td class=money>'+fmt(total)+'</td><td>'+parts.length+'개 항목</td></tr></tfoot>':'';
 return '<div class=parts><table aria-label="'+esc(name)+' 세부 매출"><thead><tr><th>세부 항목 · 출처</th><th>선정 테마</th><th class=money>매출 ('+unit+')</th><th>테마 선정 이유</th></tr></thead><tbody>'+rows+'</tbody>'+foot+'</table></div>'
}
let expanded=true;
