const app = document.querySelector('#app'), query = document.querySelector('#query');
let data, theme = '전체', mode = '전체', sort = 'purity', revision = 0;
const esc = x => String(x ?? '—').replace(/[&<>"']/g, c => '&#'+c.charCodeAt(0)+';');
const pct = n => n == null ? '—' : Number(n).toFixed(2)+'%';
const bar = n => n == null ? '—' : `<span class="track"><i style="width:${Math.max(0,Math.min(100,Number(n)))}%"></i></span><span class="percent">${pct(n)}</span>`;
const tags = f => (f.themes || '미분류').split('|').map(t => t.trim());
const back = '<a class="back" href="#/">← ETF 목록</a>';
const title = s => '<div class="hero"><h1>'+esc(s)+'</h1></div>';
async function get(url) {
  const r = await fetch(url);
  if (!r.ok) throw Error(r.status);
  return r.json();
}
function home() {
  const keyword = query.value.trim().toLowerCase();
  const byMode = data.funds.filter(f=>mode==='전체'||(f.mode||'미확인')===mode);
  const funds = byMode.filter(f => [f.code,f.name,f.manager].join(' ').toLowerCase().includes(keyword));
  const counts = new Map();
  for (const f of funds) for (const t of new Set(tags(f))) counts.set(t,(counts.get(t)||0)+1);
  const choices = [['전체',funds.length],...[...counts].sort((a,b)=>b[1]-a[1])];
  const list = funds.filter(f=>theme==='전체'||tags(f).includes(theme));
  list.sort((a,b)=>sort==='name'?a.name.localeCompare(b.name,'ko'):(b[sort]??-1)-(a[sort]??-1));
  app.innerHTML = title('테마 ETF 탐색기')+`
  <div class="modes"><div class="tabs">${['전체',...new Set(data.funds.map(f=>f.mode||'미확인'))].map(m=>`<button data-mode="${esc(m)}" aria-pressed="${m===mode}">${esc(m)} ${data.funds.filter(f=>m==='전체'||(f.mode||'미확인')===m).length}</button>`).join('')}</div><span>테마 분류 ETF 중 편입 내역이 있는 상품 기준</span></div>
  <div class="chips">${choices.map(([t,n])=>`<button class="chip" aria-pressed="${theme===t}" data-theme="${esc(t)}">${esc(t)} <small>${n}</small></button>`).join('')}</div>
  <section class="card"><div class="hh"><h2>${esc(theme)} · ETF ${list.length}개</h2>
  <select aria-label="정렬 기준" id="sort">${Object.entries({purity:'전체 테마 순도순',top:'상위 10종목 비중순',count:'편입 종목 수순',name:'이름순'}).map(([k,v])=>`<option value="${k}" ${sort===k?'selected':''}>${v}</option>`).join('')}</select></div>
  <table><thead><tr><th>#</th><th>ETF 이름</th><th>테마</th><th>운용 방식</th><th class="num">종목 수</th><th class="num">상위 10종목</th><th class="num">미분류</th><th class="num">전체 테마 순도 · 추정</th></tr></thead>
  <tbody>${list.map((f,i)=>`<tr><td>${i+1}</td><td class="fund"><a href="#/etf/${esc(f.code)}"><span class="ticker">${esc(f.code)}</span>${esc(f.name)}</a></td><td>${esc(tags(f).join(' · '))}</td><td>${esc(f.mode||'미확인')}</td><td class="num">${f.count}</td><td class="num">${pct(f.top)}</td><td class="num">${pct(f.unclassified)}</td><td class="num">${f.eligibility==='제외'?'대상 제외':f.eligibility!=='포함'?'대상 미확인':f.purity==null?'근거 부족':bar(f.purity)}</td></tr>`).join('')}</tbody></table>
  ${list.length?'':'<div class="empty">일치하는 ETF가 없습니다. 다른 이름이나 코드를 입력하세요.</div>'}</section>`;
  document.querySelector('#sort').onchange = e => { sort=e.target.value; home(); };
  app.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>{mode=b.dataset.mode;theme='전체';home();});
  app.querySelectorAll('[data-theme]').forEach(b=>b.onclick=()=>{theme=b.dataset.theme;home();});
}
function sales(h) {
  if (!h.sales.length) return '매출 자료 없음';
  return `<details><summary>매출 구성 ${h.sales.length}건</summary><div class="sales">${h.sales.map(s=>{
    const label = [...new Set([s.parent,s.item].filter(Boolean))].join(' › ') || s.status;
    const link = /^\d{14}$/.test(s.receipt)?`<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo=${s.receipt}" target="_blank" rel="noopener noreferrer">공시</a>`:'';
    return `<div>${esc(label)} · ${s.ratio==null?'—':pct(100*s.ratio)} · ${esc(s.theme||'미분류')} · ${esc(s.status)} ${link}</div>`;
  }).join('')}</div></details>`;
}
async function render() {
  const id = ++revision;
  if(!data) return;
  const hash = location.hash.slice(2);
  if(!hash) return home();
  if(hash==='method'){
    app.innerHTML=back+title('데이터와 산출 기준')+`<section class="notes">
    <b>ETF 구성</b> · Supabase의 ETF 목록과 편입 내역에 공통으로 존재하는 최신 기준일을 사용합니다.<br>
    <b>상위 10종목 비중</b> · 편입 비중이 높은 종목을 최대 10개 합산합니다. ETF의 집중도를 나타냅니다.<br>
    <b>기업 매출</b> · 공시 접수번호가 있는 기업별 매출 구성 비중입니다. 미분류와 추정 항목은 상태를 함께 표시합니다.<br>
    <b>테마 순도</b> · 전체 편입 종목별로 ETF 편입 비중과 목표 테마에 해당하는 매출 비율을 곱해 더합니다. ETF의 원래 복수 태그 중 하나에 해당하는 사업부의 메인 테마만 한 번 반영합니다. ETF 전체 기준이며 분류된 종목만으로 다시 나누지 않습니다.<br>
    <b>추정 기준</b> · 27개 테마명과 예시어를 공시 매출 항목명 및 상위 사업부명과 대조합니다. 단일 테마로 식별된 부분만 합산하므로 미분류가 많으면 실제보다 낮을 수 있습니다. 모델 확정값이 아닙니다.<br>
    <b>미분류</b> · 매출 누락, 모호한 분류, 추정 또는 잔여 항목의 ETF 내 비중입니다. 대상 여부는 선정 기준표를 따르며 미분류가 남고 일치하는 근거가 없으면 순도를 표시하지 않습니다.</section>`;
    return;
  }
  const f = data.funds.find(f=>hash==='etf/'+f.code);
  if(!f){ app.innerHTML=back+'해당 ETF를 찾을 수 없습니다.'; return; }
  app.innerHTML=back+title(f.name)+'편입 종목을 불러오는 중입니다.';
  try {
    const detail = await get('/api/etfs/'+encodeURIComponent(f.code));
    if(id!==revision)return;
    if(detail.day!==data.day) return location.reload();
    app.innerHTML=back+title(f.name)+`<div class="notes"><b>${esc(f.code)} · ${esc(f.manager)}</b>　${esc(f.benchmark)}<br>${esc(f.mode||'미확인')}　전체 테마 순도 (추정) <b>${f.eligibility==='포함'?(f.purity==null?'근거 부족':pct(f.purity)):('대상 '+esc(f.eligibility||'미확인'))}</b>　미분류 ${pct(f.unclassified)}　상위 10종목 비중 ${pct(f.top)}${f.unclassified>50?'<br><strong>편입 비중의 절반 이상이 미분류입니다. 순도 추정치가 실제보다 낮을 수 있습니다.</strong>':''}</div>
    <section class="card"><h2>편입 종목 ${f.count}개 · 매출 자료 ${f.covered}개</h2>
    <table><thead><tr><th>종목명</th><th class="num">ETF 편입 비중</th><th class="num">순도 기여도</th><th>기업별 매출 · ${esc(data.period)}</th></tr></thead>
    <tbody>${detail.holdings.map(h=>`<tr><td><span class="ticker">${esc(h.code)}</span>${esc(h.name)}</td><td class="num">${bar(h.weight)}</td><td class="num">${h.contribution==null?'—':Number(h.contribution).toFixed(2)+'%p'}</td><td>${sales(h)}</td></tr>`).join('')}</tbody></table></section>`;
  } catch { if(id===revision)app.innerHTML=back+'편입 내역을 불러오지 못했습니다.'; }
}
query.oninput=()=>{theme='전체';if(location.hash!=='#/')location.hash='#/';else render();};
window.onhashchange=()=>{window.scrollTo(0,0);render();};
get('/api/etfs').then(result=>{
  data=result;
  document.querySelector('#stamp').innerHTML=`<span>편입 기준일 <b>${esc(data.day)}</b></span><span>매출 기준 <b>${esc(data.period)}</b></span><span>공시 항목명 기준 추정 · 미분류가 많으면 순도가 낮게 표시됩니다 · <a href="#/method">산출 기준 ↗</a></span>`;
  render();
}).catch(()=>{app.textContent='목록을 불러오지 못했습니다. 서버 연결을 확인해 주세요.';});
