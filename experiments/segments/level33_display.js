// Evaluation display only. Preserve the original table and the frozen model decision.
function renderRevenueView(x){
 const box=$('dart'), t=box.querySelector('table');
 document.getElementById('fullDart')?.remove();
 document.querySelector('.dual').classList.remove('wideTable');
 if(!t)return;
 const rows=Array.from(t.rows), grid=[];
 rows.forEach((row,y)=>{
   let c=0;
   grid[y]??=[];
   for(const cell of row.cells){
     while(grid[y][c])c++;
     for(let j=y;j<y+cell.rowSpan;j++){
       grid[j]??=[];
       for(let k=c;k<c+cell.colSpan;k++)grid[j][k]=cell;
     }
     c+=cell.colSpan;
   }
 });
 const text=c=>c?.textContent.trim()||'';
 const h=grid.findIndex(row=>row.length>=5&&row.length%2===1&&row.slice(1).every((c,i)=>text(c)===(i%2?'누적':'3개월')));
 const sales=grid.filter((row,i)=>i>h&&/^(매출액|영업수익|수익)$/.test(text(row[0])));
 const labels=[];
 if(h>0&&sales.length===1){
   for(let c=2;c<grid[h].length;c+=2){
     const head=grid[h-1][c],value=sales[0][c];
     if(!text(head)||head!==grid[h-1][c-1]||head.colSpan!==2||value?.colSpan!==1||!text(value))break;
     labels.push([text(head),text(value)]);
   }
 }
 if(labels.length&&labels.length*2+1===grid[h].length){
   const full=document.createElement('details');full.id='fullDart';
   const title=document.createElement('summary');title.textContent='DART 전체 표 펼치기 · '+x.tid+' · 3개월 및 누적';
   const wrap=document.createElement('div');wrap.className='scroll';wrap.append(t);full.append(title,wrap);
   document.querySelector('.dual').after(full);
   const result=document.createElement('table');
   for(const [i,row] of [['구분',text(sales[0][0])+' · 1~9월 누적'],...labels].entries()){
     const tr=result.insertRow();
     for(const s of row){const cell=document.createElement(i?'td':'th');cell.textContent=s;tr.append(cell)}
   }
   result.className='compact';box.append(result);
 }else if(t.scrollWidth>box.clientWidth+1){
   document.querySelector('.dual').classList.add('wideTable');
 }
}
const layout=document.createElement('style');
layout.textContent='.dual.wideTable{grid-template-columns:100%}#fullDart{margin-bottom:12px}#fullDart table{min-width:min(1080px,100%)}#fullDart td{white-space:normal;min-width:96px;word-break:keep-all}#fullDart th{text-align:center!important}#dart .compact td:last-child{text-align:right;font-weight:bold}#dart .compact th{text-align:left}#dart .compact th:last-child{text-align:right}#dart td{word-break:keep-all}#dart td[style*=center]{min-width:94px}';
document.head.append(layout);
