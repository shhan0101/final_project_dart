import {load, loadEvidence, displayTheme} from './api.js';
import {brand} from './config.js';
document.title = brand.join('') + ' · ETF 테마 순도 탐색기';
const logo = document.querySelector('.logo');
const accent = document.createElement('b');
accent.textContent = brand[1];
logo.append(brand[0], accent);
const {D,H,EV,SEL,SCR,BSK} = await load().catch(error => {
  document.querySelector('#app').innerHTML = '<div class="card">데이터를 불러오지 못했습니다. <button>다시 시도</button></div>';
  document.querySelector('#app button').onclick = () => location.reload();
  throw error;
});
const $ = s => document.querySelector(s);
const LOGO = Object.fromEntries('1Q ACE ASSETPLUS BNK DAISHIN FOCUS HANARO IBK KIWOOM KODEX KoAct MIDAS MIGHTY PLUS RISE SOL TIGER TIME TIMEFOLIO UNICORN WON'.split(' ').map(k => [k, `logos/${k}.svg`]));
const LOGO_ALIAS = {'마이티': 'MIGHTY', '에셋플러스': 'ASSETPLUS'};
const lg = (name, s = 24) => { const raw = String(name || '').trim().split(/\s+/)[0], k = LOGO_ALIAS[raw] || raw;   // ETF 브랜드(이름 첫 단어) 로고, 없으면 회색 원
  return LOGO[k] ? `<img class="lg" src="${LOGO[k]}" width="${s}" height="${s}" alt="" title="${raw.replace(/[<>&"]/g, '')}">` : `<span class="lg lgf" style="width:${s}px;height:${s}px;font-size:${Math.round(s * .36)}px">${raw.slice(0, 2).replace(/[<>&"]/g, '')}</span>`; };
const z = (x, d) => Math.abs(x) < .5 / 10 ** d ? 0 : x;   // -0.0 표시 방지
const f1 = x => z(x, 1).toFixed(1), f0 = x => z(Math.round(x), 0).toString(), f2 = x => z(x, 2).toFixed(2);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const ALPHA = 0;
const plh = () => ALPHA === 0 ? '직접' : ALPHA === 1 ? '직접' : `부분 ${Math.round(ALPHA * 100)}%`;   // 표 제목용 짧은 말
const pl = () => ALPHA === 0 ? '직접' : ALPHA === 1 ? '직접' : `부분 ${Math.round(ALPHA * 100)}% 반영`;
const gpur = g => (g.direct + ALPHA * g.partial) / (g.stock_pct || 1) * 100;     // purity.json 그룹
const spur = s => (s.direct + ALPHA * s.partial) / (s.stock_pct || 1) * 100;     // history 시계열 점
const median = a => { if (!a.length) return 0; a = [...a].sort((x, y) => x - y); const m = a.length >> 1; return a.length % 2 ? a[m] : (a[m-1] + a[m]) / 2; };
const THEME_C = ['#3f8ea0','#7bb3c0','#5b6f8f','#a3b4c9','#4f7f6f','#9cc1b4','#8a7aa8','#c3b5d6','#b08a5a','#dcc7a3'];

/* ---------- 데이터 전처리 ---------- */
const includedThemes = gs => gs.flatMap(g => g.members || [g.group]);
const E = Object.create(null);            // code -> etf (+ 계산값)
D.etfs.forEach(e => {
  const stock = e.groups[0] ? e.groups[0].stock_pct : e.hd.reduce((s, h) => s + h[2], 0);
  const lines = {};      // 테마 -> {d,p,o,hold:{code:pp}, segs:[]}
  let unc = 0;
  e.hd.forEach(h => {
    unc += h[3];
    h[5].forEach(([t, d, p, o]) => {
      const L = lines[t] ??= {d: 0, p: 0, o: 0, hold: {}, segs: []};
      L.d += d; L.p += p; L.o += o; L.hold[h[0]] = (L.hold[h[0]] || 0) + d + p + o;
    });
    h[6].forEach(([sn, pp, t, rel]) => { (lines[t] ??= {d: 0, p: 0, o: 0, hold: {}, segs: []}).segs.push([h[1], sn, pp, rel, h[0]]); });
  });
  Object.values(lines).forEach(L => { L.v = L.d + L.p + L.o; L.segs.sort((a, b) => b[2] - a[2]); });
  const nseg = e.hd.reduce((s, h) => s + h[7], 0);
  E[e.code] = Object.assign(e, {stock, lines, unc, cash: 100 - stock, nseg,
    hmap: Object.fromEntries(e.hd.map(h => [h[0], h[2]]))});
});
const list = D.etfs;
const CO = Object.create(null);           // 종목코드 -> {code,name,hs:[{e,h}]}  (종목 → ETF 역인덱스)
list.forEach(e => e.hd.forEach(h => { if (!h[0]) return; (CO[h[0]] ??= {code: h[0], name: h[1], hs: []}).hs.push({e, h}); }));
const COL = Object.values(CO);
// 분류 데이터 부족: 태그된 기업이 적은 테마인데 분류된 매출이 하나도 없음 (0% 가 아니라 '모름'). 순위·중앙값에서 뺀다
const noData = g => (g.thin || g.unconfirmed >= g.stock_pct - 1e-8) && !(g.direct + g.partial);
const rows = [];         // ETF×그룹 (순위용)
list.forEach(e => e.groups.forEach(g => { if (g.na) return; const s = g.stock_pct || 1;
  rows.push({e, g, code: e.code, name: e.name, direct: g.direct / s * 100, upper: (g.direct + g.partial) / s * 100,
    partial: g.partial / s * 100, other: g.other_theme / s * 100, unc: g.unconfirmed / s * 100, n: e.n_hold, composite: e.groups.length > 1,
    get pv() { return this.direct + ALPHA * this.partial; }}); }));
const groups = {};
rows.forEach(r => (groups[r.g.group] ??= {n: 0, thin: r.g.thin, tags: r.g.tag_companies}).n++);
const order = Object.keys(groups).sort((a, b) => groups[b].n - groups[a].n);

/* ---------- 유사도 ---------- */
const lineVec = e => { const v = {}; for (const [t, L] of Object.entries(e.lines)) if (t !== '기타') v[t] = L.v; return v; };
function overlap(a, b) {
  const va = lineVec(a), vb = lineVec(b); let th = 0, ho = 0;
  for (const t in va) if (t in vb) th += Math.min(va[t], vb[t]);
  for (const c in a.hmap) if (c in b.hmap) ho += Math.min(a.hmap[c], b.hmap[c]);
  return {th, ho};
}
const simCache = {};
function similar(code) {
  return simCache[code] ??= list.filter(x => x.code !== code).map(x => ({e: x, ...overlap(E[code], x)})).sort((a, b) => b.th - a.th);
}

/* 비교용 그룹: 기준 ETF와 겹치는 표방 테마가 있으면 그걸, 없으면 첫 그룹 */

/* ---------- 근거 패널 ---------- */
const krw = v => v == null ? '–' : Math.abs(v) >= 1e12 ? (v / 1e12).toFixed(2) + '조원' : Math.abs(v) >= 1e8 ? Math.round(v / 1e8).toLocaleString('ko-KR') + '억원' : v.toLocaleString('ko-KR') + '원';
const SRC = {DART: 'DART 공시'};
const RELK = {direct: '직접', partial: '부분'};
const isFin = c => !!c?.fin;
const ruleBadge = '<span class="bd mid">팀 규칙</span>';
const verBadge = v => v === 'TABLE_CHECKED' ? '<span class="bd ok">테마 분류 통과</span>' : '<span class="bd warn">미검증</span>';
let evState = null, evOpener = null;
function openEv(code, ctx) {
  const c = EV.cos[code]; ctx = ctx || {};
  if (!c) return;
  if (!c.loaded) loadEvidence(code, c).then(() => {
    if (evState?.code === code && !$('#ev').hidden) drawEv();
  });
  const e = ctx.etf ? E[ctx.etf] : null;
  let w = e ? e.hd.filter(h => h[0] === code).reduce((s, h) => s + h[2], 0) : null; if (!(w > 0)) w = null;  // 이 ETF에 없는 종목이면 비중·기여 계산을 숨김
  const den = c.segs.length > 0;

  const decl = e ? new Set(includedThemes(e.groups)) : new Set();
  let sel = 0;
  if (ctx.seg) { let best = 1e9; c.segs.forEach((x, i) => { if (x.n !== ctx.seg) return; const d = den && w != null ? Math.abs(x.ratio * w - ctx.pp) : 0; if (d < best) { best = d; sel = i; } }); }
  evState = {code, ctx, c, w, den, decl, sel};
  drawEv();
  $('#ev').hidden = false; document.body.style.overflow = 'hidden';
  $('header.top').inert = $('#app').inert = true;
  $('#ev .x').focus();
}
function closeEv(restore) {
  $('#ev').hidden = true; document.body.style.overflow = ''; $('header.top').inert = $('#app').inert = false;
  if (restore && evOpener) {   // 화면이 다시 그려졌으면 같은 '근거 ▸' 를 다시 찾는다
    const o = evOpener, el = o.isConnected ? o : [...document.querySelectorAll('[data-ev]')].find(x => x.dataset.ev === o.dataset.ev && x.dataset.etf === o.dataset.etf && x.dataset.seg === o.dataset.seg);
    if (el) el.focus({preventScroll: true});
  }
  evOpener = null;
}
function drawEv() {
  const {code, c, w, den, decl, sel} = evState, s = c.segs[sel];
  const link = c.rcp ? `<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo=${c.rcp}" target="_blank" rel="noopener">DART 원문 열기 ↗</a> <span class="mono">${c.rcp}</span>` : '<span class="warn">연결된 공시 접수번호 없음</span>';
  const note = c.rcp_from === 'excerpt' ? '<div class="note" style="margin:2px 0 0">접수번호는 분류 근거 발췌문에서 가져왔습니다(직접 연결 기록은 없음).</div>' : '';
  const fvTxt = c.rcp ? '접수번호 연결' : '미연결';
  const verified = c.segs.filter(x => x.v === 'TABLE_CHECKED').length;
  $('#ev').innerHTML = `<div class="dlg"><button class="x" aria-label="닫기">✕</button>
    <h2>${esc(c.n)} <span class="code">${evState.code}</span></h2>
    <div class="lead" style="margin:2px 0 0">${w != null ? `이 ETF 편입 비중 <b>${f2(w)}%</b> · ` : ''}${isFin(c) ? '금융회사 · 팀 규칙 적용' : `부문 ${c.segs.length}개 중 테마 분류 통과 ${verified}개`}</div>
    <div class="sec">① 매출 데이터 출처</div>
    <dl class="kv"><dt>원천</dt><dd>${esc(SRC[c.src] || c.src || '기록 없음')}${c.file ? ` · 파일 ${esc(c.file)}` : ''}</dd>
      <dt>기간</dt><dd>${esc(c.per || '-')} ${esc(c.pb || '')} 기준</dd>
      <dt>공시</dt><dd>${link}${note}</dd>
    <dt>표·셀 위치</dt><dd>${esc(s?.c || "기록 없음")}</dd>
      <dt>공시 목록 상태</dt><dd>${esc(fvTxt)}</dd></dl>
    ${c.fin ? '<p class="note">금융업 사업부별 태그가 없어 회사 전체를 한 항목으로 표시합니다.</p>' : ""} ${c.segs.length ? `<div class="sec">② 부문 매출과 순도 기여</div>
    <table class="segt"><thead><tr><th>부문</th><th class="n">매출</th><th class="n">비중</th><th>테마</th><th>검증</th>${w != null && den ? '<th class="n">ETF 기여 %p</th>' : ''}</tr></thead><tbody>
    ${c.segs.map((x, i) => { const mine = decl.has(x.group);
      return `<tr class="clk ${i === sel ? 'pick' : ''}" data-i="${i}" tabindex="0" data-key><td>${esc(x.n)}</td><td class="n" data-l="매출">${c.currency === 'KRW' ? krw(x.r) : esc(x.r?.toLocaleString() || '–') + ' ' + esc(c.currency)}</td><td class="n" data-l="비중">${den ? f1(x.ratio * 100) + '%' : '–'}</td>
      <td>${x.t ? `<span class="tagp" style="${mine ? 'background:var(--teal-d);color:#fff' : ''}">${esc(x.t)}${RELK[x.l] ? ' · ' + RELK[x.l] : ''}</span>` : '<span class="note">미분류</span>'}</td>
      <td>${verBadge(x.v)}</td>${w != null && den ? `<td class="n" data-l="ETF 기여">${f2(x.ratio * w)}%p</td>` : ''}</tr>`; }).join('')}</tbody></table>
    <p class="note">공시에서 추출한 매출 비중을 적용합니다. 미분류 항목은 순도에 포함하지 않습니다.</p>
    <div class="sec">③ 선택한 부문의 분류 근거 — ${esc(s.n)}</div>
    <dl class="kv"><dt>분류</dt><dd>${s.t ? `<b>${esc(s.t)}</b> · ${esc(RELK[s.l] || s.l || '')} 연관` : '미분류'} ${verBadge(s.v)}<span class="bd mid" title="분류 모델 ${esc(EV.model)}">AI 초안</span></dd>
      <dt>사유</dt><dd>${esc(s.w || '기록 없음')}</dd></dl>
    ${s.e ? `<div class="quote">${esc(s.e)}</div><div class="note" style="margin-top:4px">분류 근거 · 원문은 DART에서 확인하세요.</div>` : esc(c.error || '')}
    ${w != null ? `<div class="calc">편입 비중 <b>${f2(w)}%</b> × 매출 비중 ${f2(s.ratio*100)}% = <b>${f2(s.ratio*w)}%p</b> ${decl.has(s.group) ? "(표방 테마 기여)" : ""}</div>` : ""}`
    : `<div class="sec">② 부문 매출 데이터 없음</div><p class="note">이 기업은 부문별 매출이 확보되지 않아 순도에서 <b>미확인</b>으로 처리됩니다.${c.ct ? ` 회사 단위 분류 후보: ${esc(c.ct)}(${esc(c.cb || '')}).` : ''}</p>`}
    ${isFin(c) ? '' : `<p class="note" style="margin-top:12px">부문 분류는 AI 초안이며 ${EV.cos[evState.code].segs.length ? '대부분' : ''} 사람 검증 전입니다. 노출도 측정이며 평가가 아닙니다.</p>`}</div>`;
  $('#ev .x').onclick = () => closeEv(true);
  document.querySelectorAll('#ev tr[data-i]').forEach(tr => tr.onclick = () => { evState.sel = +tr.dataset.i; drawEv(); $(`#ev tr[data-i="${evState.sel}"]`).focus({preventScroll: true}); });
}
$('#ev').onclick = ev => { if (ev.target.id === 'ev') closeEv(true); };
document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && !$('#ev').hidden) closeEv(true); });
// 마우스로 누르는 표 제목·행도 Enter·스페이스로 누를 수 있게
document.addEventListener('keydown', ev => { if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches('[data-key]')) { ev.preventDefault(); ev.target.click(); } });
document.addEventListener('click', ev => {
  const b = ev.target.closest('[data-ev]'); if (!b) return;
  ev.preventDefault(); ev.stopPropagation();
  evOpener = b;
  openEv(b.dataset.ev, {etf: b.dataset.etf, seg: b.dataset.seg, pp: parseFloat(b.dataset.pp)});
}, true);

/* ---------- 라우팅 ---------- */
function go(h) { location.hash = '#/' + h; }
// 방문 기록마다 번호를 붙여, 뒤로·앞으로 이동이면 보던 스크롤 위치를 되살린다
if ('scrollRestoration' in history) history.scrollRestoration = 'manual';
const scrollPos = {};
let pageKey = (history.state && history.state.k) || Date.now();
history.replaceState({k: pageKey}, '');
window.onhashchange = () => {
  scrollPos[pageKey] = window.scrollY;
  const back = history.state && history.state.k;
  if (back) pageKey = back; else { pageKey = Date.now() + Math.random(); history.replaceState({k: pageKey}, ''); }
  closeEv(); state.open.clear(); state.more = false; coAll = false; route();
  if (back) window.scrollTo(0, scrollPos[pageKey] || 0);
};   // 이벤트 객체가 keep 인자로 들어가 스크롤이 유지되던 문제 방지
let state = {theme: order.find(k => !groups[k].thin) || order[0], sortK: 'pv', asc: false, cmpA: null, cmp: null, simBy: 'ho', hg: null, hp: 5, hm: null, hmore: false, open: new Set()};
function route(keep) {
  const h = location.hash.replace(/^#\/?/, '');
  if (!keep) { window.scrollTo(0, 0); whyKey = null; }
  if (h.startsWith('etf/')) {
    const [code, sec, grp] = h.slice(4).split('/');
    if (sec === 'history' && grp && !keep) { state.hg = displayTheme(decodeURIComponent(grp)); state.hm = H.dates[H.dates.length - 1]; }
    detailPage(code);
    if (sec === 'history' && !keep && $('#history')) window.scrollTo(0, $('#history').getBoundingClientRect().top + window.scrollY - (getComputedStyle($('header.top')).position === 'sticky' ? $('header.top').offsetHeight : 0) - 10);
  }
  else if (h.startsWith('co/')) companyPage(h.slice(3));
  else if (h === 'compare' || h.startsWith('compare/')) comparePage(...h.split('/').slice(1));
  else if (h === 'my') myPage();
  else if (h === 'basket') basketPage();
  else if (h === 'method') methodPage();
  else home();
}
const REPORT = `${D.source_period.slice(0, 4)}년 ${Math.ceil(+D.source_period.slice(5, 7) / 3)}분기 보고서`;
$('#bandTxt').textContent = `기준일 ${D.base_date} · ETF ${list.length}개 · 매출 분류 AI 초안(${REPORT})`;
$('#bandTxt').title = `분류 모델 ${D.model}`;

/* ---------- 검색 ---------- */
const q = $('#q'), sg = $('#sugg');
q.oninput = () => {
  const nm = x => x.toLowerCase().replace(/\s+/g, ''), s = nm(q.value); if (!s) { sg.style.display = 'none'; return; }
  const hit = x => nm(x.name).includes(s) || x.code.toLowerCase().includes(s);
  const ma = list.filter(hit), m = ma.slice(0, 6);
  const ca = COL.filter(hit).sort((a, b) => b.hs.length - a.hs.length), cm = ca.slice(0, 6);
  const more = a => a.length > 6 ? ` ${a.length}개 중 6개 · 더 입력하면 좁혀집니다` : '';
  sg.innerHTML = (m.length ? `<div class="sh">ETF${more(ma)}</div>` : '') + m.map(e => `<div data-c="${e.code}"><span class="lgi">${lg(e.name, 20)}</span><b>${e.code}</b><span>${esc(e.name)}</span></div>`).join('')
    + (cm.length ? `<div class="sh">종목 · 이 종목을 담은 ETF 보기${more(ca)}</div>` : '') + cm.map(c => `<div data-k="${c.code}"><b>${c.code}</b><span>${esc(c.name)}</span><em>${c.hs.length}개 ETF</em></div>`).join('')
    || '<div>결과 없음</div>';
  sg.style.display = 'block';
};
sg.onclick = ev => { const d = ev.target.closest('[data-c],[data-k]'); if (d) { go(d.dataset.k ? 'co/' + d.dataset.k : 'etf/' + d.dataset.c); q.value = ''; sg.style.display = 'none'; } };
q.onkeydown = ev => {
  const items = [...sg.querySelectorAll('[data-c],[data-k]')];
  let i = items.findIndex(x => x.classList.contains('on'));
  if ((ev.key === 'ArrowDown' || ev.key === 'ArrowUp') && items.length) {
    ev.preventDefault();
    if (i >= 0) items[i].classList.remove('on');
    i = ev.key === 'ArrowDown' ? (i + 1) % items.length : (i <= 0 ? items.length : i) - 1;
    items[i].classList.add('on'); items[i].scrollIntoView({block: 'nearest'});
  } else if (ev.key === 'Enter') { const d = items[i] || items[0]; if (d) d.click(); }
  else if (ev.key === 'Escape') sg.style.display = 'none';
};
document.addEventListener('click', ev => { if (!ev.target.closest('.search')) sg.style.display = 'none'; });

/* ---------- 공용 조각 ---------- */
function stackBar(r) {
  const seg = [[r.direct, 'var(--direct)', '직접'], [r.partial, 'var(--partial)', '부분'], [r.other, 'var(--other)', '다른 테마'], [r.unc, null, '미확인']];
  return `<div class="stk" role="img" aria-label="직접 ${f1(r.direct)}%, 부분 ${f1(r.partial)}%, 다른 테마 ${f1(r.other)}%, 미확인 ${f1(r.unc)}%">` +
    seg.filter(s => s[0] > .05).map(s => `<span title="${s[2]} ${f1(s[0])}%" class="${s[1] ? '' : 'hatch'}" style="width:${s[0]}%;${s[1] ? 'background:' + s[1] : ''}"></span>`).join('') + '</div>';
}
const legend = `<div class="legend"><span><i style="background:var(--direct)"></i>직접 연관 매출</span><span><i style="background:var(--other)"></i>다른 테마 매출</span><span><i class="hatch"></i>미확인</span></div>`;
const link = c => `<a class="l" href="#/etf/${c}">`;
function rankOf(code, group) {
  const rs = rows.filter(r => r.g.group === group && !noData(r.g)).sort((a, b) => b.pv - a.pv);
  const i = rs.findIndex(r => r.code === code); return {i: i + 1, n: rs.length, med: median(rs.map(r => r.pv))};
}

/* ---------- 홈: 테마별 순도 순위 ---------- */
function home() {
  const th = state.theme, g = groups[th];
  const filtered = rows.filter(r => !state.mode || SEL[r.code].mode.kind === state.mode);
  const codes = new Set(filtered.map(r => r.code));
  const counts = new Map();
  for (const r of filtered) counts.set(r.g.group, (counts.get(r.g.group) || 0) + 1);
  const ls = filtered.filter(r => r.g.group === th);
  const k = state.sortK;
  ls.sort((a, b) => (k === 'name' ? a.name.localeCompare(b.name, 'ko') : a[k] - b[k]) * (state.asc ? 1 : -1));
  ls.sort((a, b) => noData(a.g) - noData(b.g));
  const allMed = median(filtered.filter(r => !noData(r.g)).map(r => r.pv));
  const rk = f => { const m = {}; ls.filter(r => !noData(r.g)).sort((a, b) => f(b) - f(a)).forEach((r, i) => m[r.code] = i + 1); return m; };
  const rk0 = ALPHA > 0 ? rk(r => r.direct) : null;
  const place = rk(r => r.pv);   // # 는 정렬과 관계없이 순도 순위
  const so = (key, mh) => `class="s${key === 'name' ? '' : ' n'}${mh ? ' mh' : ''}" data-k="${key}" tabindex="0" data-key${k === key ? ` aria-sort="${state.asc ? 'ascending' : 'descending'}"` : ''}`;
  const chg = r => { if (!rk0) return ''; const d = rk0[r.code] - place[r.code]; return d ? `<span class="rk ${d > 0 ? 'up' : 'dn'}" title="직접만 볼 때 ${rk0[r.code]}위 → 현재 설정 ${place[r.code]}위">${d > 0 ? '▲' : '▼'}${Math.abs(d)}</span>` : ''; };
  $('#app').innerHTML = `
  <div class="hs"><div class="sh"><b>한눈에 보기</b><span class="sd">지금 화면에 들어 있는 ETF와 순도 요약</span></div>
  <div class="hero" style="display:none"><h1>${state.mode ? state.mode + " ETF 순도" : document.body.dataset.skin ? '테마 ETF 순도' : 'ETF가 표방한 테마를, 매출은 얼마나 따라가고 있을까?'}</h1>
    <p>종목 이름이 아니라 <b>사업 부문 매출</b>로 ETF를 분해합니다. 테마를 고르면 같은 테마를 표방하는 ETF를 순도 순으로 비교합니다. ETF 이름을 누르면 상세 분해 화면으로 이동합니다.</p></div>
  <div class="kpis">
    <div class="kpi"><b>${codes.size}</b><span>순도 대상 ETF</span></div>
    <div class="kpi"><b>${counts.size}</b><span>테마</span></div>
    <div class="kpi hl"><b>${f1(allMed)}%</b><span>ETF·테마별 순도 중앙값</span></div>
    <div class="kpi"><b>${new Set(filtered.filter(r => r.unc > 30).map(r => r.code)).size}개</b><span>미확인 30% 초과 ETF (데이터 보강 필요)</span></div>
  </div></div>
  ${movers(codes)}
  <div class="hs card"><div class="sh"><b>테마별 ETF 순위</b><span class="sd">테마를 고르면 그 테마 ETF를 순도 높은 순으로 보여 줍니다</span></div>
    <div class="chipbar"><div class="chips" id="chips">${order.map(t => `<button class="chip ${groups[t].thin ? 'thin' : ''}" aria-pressed="${t === th}" data-g="${esc(t)}"
      title="${groups[t].thin ? '이 테마로 태그된 기업이 ' + groups[t].tags + '곳뿐 — 순도가 낮게 나올 수 있음' : ''}">${esc(t)}<small>${counts.get(t) || 0}</small></button>`).join('')}</div></div>
    <div class="filter" style="justify-content:flex-end">
    <select id="modeFilter" aria-label="운용 방식" title="홈 요약과 순위에 함께 적용됩니다">
      <option value="">운용 방식 전체</option>
      ${['액티브','패시브'].map(m => `<option ${state.mode === m ? 'selected' : ''}>${m}</option>`).join('')}
    </select></div>
    <div class="thinslot">${g.thin ? `<div class="callout" title="순도가 낮은 것은 ETF 탓이 아니라 분류 체계가 얇기 때문일 수 있어 순위를 해석하지 마세요.">⚠ 태그된 기업 ${g.tags}곳뿐 — 분류가 얇아 순도가 낮아도 ETF 탓이 아닐 수 있습니다</div>` : ''}${legend}</div>
    <div class="hh rkhead"><b>${esc(th)} ETF 순위</b><span>ETF ${ls.length}개 · 순도(${pl()}) 중앙값 ${ls.some(r => !noData(r.g)) ? f1(median(ls.filter(r => !noData(r.g)).map(r => r.pv))) + '%' : ls.length ? '– (분류 데이터 부족)' : '–'}</span></div>
    <table class="fx wide mob"><colgroup><col style="width:48px"><col class="ce" style="width:38%"><col class="mh"><col class="cp" style="width:96px"><col style="width:68px"><col class="mh" style="width:52px"></colgroup><thead><tr><th class="n" title="순도 순위">#</th><th ${so('name')}>ETF</th><th class="mh">구성 (주식 편입분 = 100%)</th>
      <th ${so('pv')} style="white-space:nowrap">순도(${plh()})</th><th ${so('unc')}>미확인</th><th ${so('n', 1)}>종목</th></tr></thead>
    <tbody>${ls.length ? '' : '<tr><td colspan="6" class="empty">이 운용 방식에 해당하는 ETF가 없습니다.</td></tr>'}${ls.map(r => { const no = noData(r.g); return `<tr class="clk" data-c="${r.code}"><td class="n">${no ? '–' : place[r.code] + chg(r)}</td>
      <td class="lgt"><span class="lgc">${lg(r.name, 30)}</span>${link(r.code)}<b>${esc(r.name)}</b></a>${r.composite ? ' <span class="pill" style="font-size:11px;padding:0 7px">복합</span>' : ''} ${modePill(r.code)}<small>${r.code} · ${esc(r.e.issuer || '')}</small></td>
      <td class="mh">${stackBar(r)}</td><td class="n">${no ? '<span class="note">분류 부족</span>' : '<b style="font-size:15px">' + f1(r.pv) + '%</b>'}</td>
      <td class="n" style="${r.unc > 30 ? 'color:var(--bad);font-weight:600' : ''}">${f1(r.unc)}%</td><td class="n mh">${r.n}</td></tr>`; }).join('')}</tbody></table>
    <p class="note">종목별 합산 기준은 ETF 상세의 ‘순도 계산 테마’에서 확인할 수 있습니다. 순도는 해당 매출 기여 합계를 주식 편입 비중으로 나눈 값입니다. 미확인 매출은 분모에 포함합니다.</p>
  </div>`;
  $('#modeFilter').onchange = event => { const y = event.target.getBoundingClientRect().top;
    state.mode = event.target.value;
    home();
    window.scrollBy(0, $('#modeFilter').getBoundingClientRect().top - y);
    $('#modeFilter').focus({preventScroll:true}); };
  $('#chips').onclick = ev => { const b = ev.target.closest('.chip'); if (b) { state.theme = b.dataset.g; home(); [...document.querySelectorAll('.chip')].find(x => x.dataset.g === state.theme).focus({preventScroll: true}); } };
  document.querySelectorAll('th.s').forEach(t => t.onclick = () => { const kk = t.dataset.k; state.asc = state.sortK === kk ? !state.asc : kk === 'name'; state.sortK = kk; home(); $(`th.s[data-k="${kk}"]`).focus({preventScroll: true}); });
  document.querySelectorAll('tr.clk').forEach(t => t.onclick = ev => { if (!ev.target.closest('a')) go(t.dataset.go || 'etf/' + t.dataset.c); });
}

function mvDelta(v, m) {   // 현재 엄격도 기준 순도 변화(%p)
  const a = v.series.find(s => s.date === m.from), b = v.series.find(s => s.date === m.to);
  return a && b ? spur(b) - spur(a) : m.delta_purity;
}
// 순도가 움직인 방향으로 기여가 가장 컸던 종목(현재 엄격도 기준)
function mvCause(m, d) {
  const c = x => x[3] + ALPHA * x[4];
  const t = (m.all || []).filter(x => c(x) * d > 0).sort((a, b) => Math.abs(c(b)) - Math.abs(c(a)))[0];
  if (!t) return '특정 종목 하나로 설명되지 않음';
  const [n, wa, wb] = t;
  return `${esc(n)} ${wa === 0 ? '편입' : wb === 0 ? '편출' : `${f1(wa)}% → ${f1(wb)}%`} <span class="note" style="margin:0">(기여 ${c(t) > 0 ? '+' : ''}${f2(c(t))}%p)</span>`;
}
function movers(codes) {
  const L = [];
  Object.entries(H.etfs).forEach(([code, gs]) => Object.entries(gs).forEach(([g, v]) => { const m = v.moves[v.moves.length - 1]; if (m && codes.has(code)) L.push({code, g, m, d: mvDelta(v, m)}); }));
  if (!L.length) return '';
  const last = L[0].m;
  L.sort((a, b) => Math.abs(b.d) - Math.abs(a.d));
  return `<div class="hs card"><div class="sh"><b>최근 순도 급변</b><span class="sd">${sd(last.from)} → ${sd(last.to)} 사이 순도가 크게 바뀐 ETF · 누르면 변화 원인(순도 이력)으로 이동</span></div>
    <table class="fx mob"><colgroup><col class="ce" style="width:28%"><col class="mh" style="width:16%"><col style="width:110px"><col class="mh"></colgroup><thead><tr><th>ETF</th><th class="mh">테마</th><th class="n">순도 변화</th><th class="mh">가장 크게 기여한 종목</th></tr></thead><tbody>
    ${L.slice(0, 8).map(({code, g, m, d}) => `<tr class="clk" data-c="${code}" data-go="etf/${code}/history/${encodeURIComponent(g)}"><td class="lgt"><span class="lgc">${lg(E[code].name, 30)}</span><a class="l" href="#/etf/${code}/history/${encodeURIComponent(g)}"><b>${esc(E[code].name)}</b></a><small>${code}</small><small class="mo">${esc(g)} · ${mvCause(m, d)}</small></td><td class="mh">${esc(g)}</td><td class="n">${dlt(d)}</td>
      <td class="mh">${mvCause(m, d)}</td></tr>`).join('')}</tbody></table></div>`;
}

/* ---------- 상세 페이지 ---------- */
function detailPage(code) {
  const e = E[code];
  if (!e) { $('#app').innerHTML = `<div class="empty">${esc(code)} — 순도 계산 대상이 아니거나 없는 ETF입니다. <a href="#/">목록으로</a></div>`; return; }
  const cov = e.hd.filter(h => h[4] !== 1).reduce((s, h) => s + h[2], 0) / (e.stock || 1) * 100;
  const gs = e.groups.filter(g => !g.na);

  $('#app').innerHTML = `
  <div class="crumb"><a href="#/">ETF 탐색기</a> / ${code}</div>
  <div class="hs dt">
  <h1><span class="lgh">${lg(e.name, 38)}</span>${esc(e.name)} <small>${code}</small></h1>
  <div class="meta"><span class="pill">${e.groups.length > 1 ? '복합 테마 · ' + e.groups.map(g => esc(g.group)).join(' + ') : e.groups[0]?.members?.length > 1 ? '테마 합산' : '단일 테마'}</span>
    <span>${esc(e.issuer || '')}</span><span>· ${esc(e.index || '')}</span><span>· ${e.listed} 상장</span><span>· ${e.n_hold}종목</span><span>· 기준일 ${D.base_date}</span> ${modePill(e.code)}</div>

  <div class="lead">순도 계산 테마 · ${gs.map(g => esc(includedThemes([g]).join(" + "))).join(" / ") || "산출 제외"}</div>
  <div class="kpis">
    ${gs.map(g => { const s = g.stock_pct || 1, r = rankOf(code, g.group);
      if ((g.thin || g.unconfirmed >= g.stock_pct - 1e-8) && !(g.direct + g.partial)) return `<div class="kpi hl"><b style="color:var(--muted,#8a94a3)">–</b><span>${esc(g.group)} 순도 · 분류 데이터 부족</span><div class="rank">${esc(g.group)}로 분류된 매출이 거의 없어 순위를 매기지 않습니다</div></div>`;
      return `<div class="kpi hl"><b>${f1(gpur(g))}%</b><span>${esc(g.group)} 순도(${pl()})</span>
      <div class="rank">${esc(g.group)} ETF ${r.n}개 중 <strong>${r.i}위</strong> · 중앙값 ${f1(r.med)}%${g.thin ? ' · ⚠표본 적음' : ''}</div></div>`; }).join('')}
    <div class="kpi"><b>${f1(e.unc / (e.stock || 1) * 100)}%</b><span>미확인 (주식 편입분 대비)</span></div>
    <div class="kpi"><b>${f1(cov)}%</b><span>부문 데이터가 있는 종목 비중</span></div>
  </div>
  ${gs.length ? mismatch(e, gs) : '<div class="callout">순도 산출 대상에서 제외된 ETF입니다. 편입 내역만 참고하세요.</div>'}
  </div>

  <div class="card hs dt" id="lines"></div>
  <aside id="similar" aria-label="유사 ETF"></aside>
  <div class="card hs dt" id="rules"></div>
  <div class="card hs dt" id="history"></div>
  <div class="card hs dt hold" id="holdings"></div>
  <div class="card hs dt" id="trust"></div>
  <footer>노출도 측정이며 평가·추천이 아닙니다. 부문→테마 분류는 AI 초안으로 대부분 미검증입니다.</footer>`;
  renderLines(e, gs); renderSimilar(e); renderRules(e, gs); renderHistory(e, gs); renderHoldings(e, gs); renderTrust(e, cov);
}

/* 표방 테마 vs 실제 최대 노출 */
const LOW_TOP = 30;   // 가장 큰 테마의 ETF 내 비중(%)이 이보다 낮으면 '그칩니다'
const hasFinal = w => { const c = w.charCodeAt(w.length - 1); return c >= 0xAC00 && c <= 0xD7A3 && (c - 0xAC00) % 28 > 0; };   // 받침
function mismatch(e, gs) {
  const lv = Object.entries(e.lines).filter(([t]) => t !== '기타').sort((a, b) => b[1].v - a[1].v);
  if (!lv.length) return '';
  const top = lv[0], declared = includedThemes(gs);
  if (declared.includes(top[0]) && top[1].v < LOW_TOP) {
    const t = esc(top[0]), v = `<b>${f1(top[1].v)}%에 그칩니다</b>`;
    return `<div class="callout info">${declared.length > 1 ? `표방 테마(${declared.map(esc).join(', ')}) 중 가장 큰 것은 ${t}${hasFinal(top[0]) ? '이지만' : '지만'}` : `${t}${hasFinal(top[0]) ? '이' : '가'} 가장 큰 테마이지만`}, ${v}.</div>`;
  }
  if (declared.includes(top[0]) && declared.length > 1) return `<div class="callout info">표방 테마(${declared.map(esc).join(', ')}) 중 실제 매출 노출이 가장 큰 것은 <b>${esc(top[0])} ${f1(top[1].v)}%</b>입니다.</div>`;
  if (declared.includes(top[0])) return `<div class="callout info">표방 테마(${declared.map(esc).join(', ')})가 실제로도 가장 큰 매출 노출입니다 — ${esc(top[0])} ${f1(top[1].v)}%.</div>`;
  const miss = gs.filter(noData).map(g => esc(g.group)).join(', '), known = gs.filter(g => !noData(g)).map(g => esc(g.group)).join(', ');
  if (miss && !known) return `<div class="callout info">${miss} 매출은 분류 데이터가 부족합니다. 분류된 매출 중 가장 큰 것은 <b>${esc(top[0])} ${f1(top[1].v)}%</b>입니다.</div>`;
  if (miss) return `<div class="callout">표방 테마 <b>${known}</b>보다 <b>${esc(top[0])} ${f1(top[1].v)}%</b>의 매출 노출이 큽니다. 이름과 실제 노출이 다를 수 있습니다. ${miss} 매출은 분류 데이터가 부족합니다.</div>`;
  return `<div class="callout">표방 테마는 <b>${declared.map(esc).join(', ')}</b>이지만, 매출 기준 가장 큰 노출은 <b>${esc(top[0])} ${f1(top[1].v)}%</b>입니다. 이름과 실제 노출이 다를 수 있습니다.</div>`;
}

/* ② 테마(사업 라인) 표 */
function renderLines(e, gs) {
  const decl = new Set(includedThemes(gs));
  const ent = Object.entries(e.lines).sort((a, b) => b[1].v - a[1].v);
  const top = ent.slice(0, 10), rest = ent.slice(10);
  const topN = (L, n = 3) => Object.entries(L.hold).sort((a, b) => b[1] - a[1]).slice(0, n).map(([c]) => (e.hd.find(h => h[0] === c) || [])[1]).filter(Boolean);
  const row = ([t, L]) => { const dsh = L.d + L.p ? L.d / (L.d + L.p) * 100 : 0, open = state.open.has(t);
    return `<tr class="clk ${decl.has(t) ? 'me' : ''}" data-t="${esc(t)}" tabindex="0" data-key aria-expanded="${open}"><td><b>${esc(t)}</b>${decl.has(t) ? ' <span class="tagp">표방</span>' : ''}<small>${Object.keys(L.hold).length}개 종목 ${open ? '▾' : '▸'}</small></td>
      <td><div class="bar"><i style="width:${Math.min(100, L.v / (top[0][1].v || 1) * 100)}%"></i></div></td><td class="n"><b>${f1(L.v)}%</b></td>
      <td class="gp" title="직접 ${f1(L.d)}%p / 부분 ${f1(L.p)}%p">${L.d + L.p ? `<div class="seg2"><i style="width:${dsh}%;background:var(--direct)"></i><i style="width:${100 - dsh}%;background:var(--partial)"></i></div>` : ""}<small>${L.d + L.p ? '직접 ' + f0(dsh) + '%' : '–'}</small></td>
      <td class="gp">${topN(L).map(esc).join(', ')}</td></tr>` +
      (open ? Object.entries(L.hold).sort((a, b) => b[1] - a[1]).map(([c, pp]) => {
        const h = e.hd.find(x => x[0] === c) || [], tg = (h[5] || []).find(x => x[0] === t) || [t, 0, 0, 0];
        const segs = (h[6] || []).filter(x => x[2] === t), rel = tg[1] > 0 && tg[2] > 0 ? '직접·부분' : tg[1] > 0 ? '직접' : tg[2] > 0 ? '부분' : '기타';
        return `<tr class="sub"><td colspan="2">${esc(h[1])}${segs.length ? ' · ' + segs.map(x => esc(x[0])).join(', ') : ''}</td><td class="n">${f2(pp)}%</td><td class="gp">${rel}</td><td class="gp">${EV.cos[c] ? `<a class="l" href="#" data-ev="${c}" data-etf="${e.code}"${segs[0] ? ` data-seg="${esc(segs[0][0])}" data-pp="${segs[0][1]}"` : ''}>근거 ▸</a>` : ''}</td></tr>`; }).join('') : ''); };
  $('#lines').innerHTML = `<div class="hh"><h2>테마별 사업 라인<small>편입 종목을 사업 부문 매출로 나눈 비중</small></h2></div>
    <p class="lead desc">${esc(e.name)}의 편입 종목을 사업 부문 매출로 쪼갠 결과, 가장 큰 테마는 <b>${esc(top[0] ? top[0][0] : '-')}</b> ${top[0] ? f1(top[0][1].v) : 0}%입니다.</p>
    <table class="fx fxs lt"><colgroup><col style="width:17%"><col style="width:21%"><col style="width:84px"><col style="width:210px"><col></colgroup><thead><tr><th>테마</th><th></th><th class="n">ETF 내 비중</th><th class="gp">직접 연관</th><th class="gp">대표 종목</th></tr></thead><tbody id="lb">
    ${top.map(row).join('')}
    ${state.more ? rest.map(row).join('') : rest.length ? `<tr class="clk" id="moreRow" tabindex="0" data-key><td colspan="2"><a class="l">나머지 테마 (${rest.length}) ▾</a></td><td class="n"><b>${f1(rest.reduce((s, [, L]) => s + L.v, 0))}%</b></td><td colspan="2"></td></tr>` : ''}
    <tr><td colspan="2" style="color:var(--ink2)">미확인<small>매출 누락·분류 불가</small></td><td class="n">${f1(e.unc)}%</td><td class="gp" colspan="2">${e.unc > .05 ? `<div class="stk"><span class="hatch" style="width:${Math.min(100, e.unc)}%"></span></div>` : ""}</td></tr>
    <tr><td colspan="2" style="color:var(--ink2)">현금·기타 (주식 외)${e.cash < -0.05 ? '<small>구성종목 비중 합이 100%를 넘어 음수로 표시됩니다</small>' : ''}</td><td class="n">${f1(e.cash)}%</td><td colspan="2"></td></tr>
    <tr class="foot"><td colspan="2">합계</td><td class="n">100%</td><td colspan="2"></td></tr></tbody></table>
    <p class="note">회사 매출을 사업 부문별로 쪼개 편입 비중으로 가중한 값입니다. 행을 누르면 그 테마 매출이 있는 종목이 모두 펼쳐집니다.</p>`;
  const more = $('#moreRow');
  if (more) more.onclick = () => { state.more = true; renderLines(e, gs); document.querySelectorAll('#lb tr[data-t]')[top.length]?.focus({preventScroll: true}); };
  bindLines();
  function bindLines() { document.querySelectorAll('#lb tr[data-t]').forEach(tr => tr.onclick = () => { const t = tr.dataset.t; state.open.has(t) ? state.open.delete(t) : state.open.add(t); renderLines(e, gs); [...document.querySelectorAll('#lb tr[data-t]')].find(x => x.dataset.t === t).focus({preventScroll: true}); }); }
}

/* ④ ETF 비교 (별도 탭): 두 장의 카드 · 테마 구성 · 담은 종목 비교 */
function comparePage(a, b) {
  a = E[a] ? a : E[state.cmpA] ? state.cmpA : list[0].code;
  b = E[b] && b !== a ? b : E[state.cmp] && state.cmp !== a ? state.cmp : simBy(a, 'ho')[0].e.code;
  state.cmpA = a; state.cmp = b;
  const A = E[a], B = E[b], ov = overlap(A, B);
  const card = (x, k, skip) => {
    const g = x.groups.filter(y => !y.na && !noData(y)).sort((p, q) => gpur(q) - gpur(p))[0];
    return `<section class="ccard ${k}"><label class="csel"><i>${k.toUpperCase()}</i><select id="cmp${k.toUpperCase()}" aria-label="ETF ${k.toUpperCase()}">${list.filter(y => y.code !== skip).map(y => `<option value="${y.code}" ${y.code === x.code ? 'selected' : ''}>${esc(y.name)} · ${y.code}</option>`).join('')}</select></label>
      <p>${esc(x.issuer || '')} · ${x.listed} 상장 · ${x.n_hold}종목</p>
      <div class="ckp"><div><strong>${g ? f1(gpur(g)) + '%' : '–'}</strong><small>${g ? esc(g.group) + ' 순도' : '순도 · 분류 데이터 부족'}</small></div>
      <div><strong>${f1(x.unc / (x.stock || 1) * 100)}%</strong><small>미확인</small></div></div></section>`;
  };
  $('#app').innerHTML = `<div class="cmppage"><div class="crumb"><a href="#/">ETF 탐색기</a> / ETF 비교</div><h1>ETF 비교</h1>
    <p class="lead">두 ETF를 골라, 담은 종목과 테마 구성이 얼마나 겹치는지 나란히 비교합니다.</p>
    <div class="ccards">${card(A, 'a')}
      <div class="cmid"><div><strong>${f0(ov.ho)}%</strong><small>같은 종목</small></div><div><strong>${f0(ov.th)}%</strong><small>같은 테마</small></div></div>
      ${card(B, 'b', a)}</div>
    ${themeCompare(A, B)}${holdingCompare(A, B)}
    <p class="note">겹침 = 종목별(테마별) 비중 중 작은 쪽의 합(%p). 테마는 어느 한쪽이 3% 이상인 것만 표시합니다. 노출도 측정이며 평가·추천이 아닙니다.</p></div>`;
  const change = (x, y) => { history.replaceState(history.state, '', `#/compare/${x}/${y}`); comparePage(x, y); };
  $('#cmpA').onchange = ev => { change(ev.target.value, ev.target.value === b ? a : b); $('#cmpA').focus(); };   // B와 같은 것을 고르면 서로 바꾼다
  $('#cmpB').onchange = ev => { change(a, ev.target.value); $('#cmpB').focus(); };
}
function themeCompare(A, B) {
  const la = lineVec(A), lb = lineVec(B);
  const rs = [...new Set([...Object.keys(la), ...Object.keys(lb)])].map(t => [t, la[t] || 0, lb[t] || 0])
    .filter(r => r[1] >= 3 || r[2] >= 3).sort((x, y) => Math.max(y[1], y[2]) - Math.max(x[1], x[2]));
  return `<div class="hs"><div class="sh"><b>테마 구성</b><span class="sd">어느 한쪽이 3% 이상인 테마</span></div><div class="cmir">${rs.map(([t, x, y]) => `<div><span class="va">${f1(x)}%</span><span class="ta"><i style="width:${Math.min(100, x)}%"></i></span><span class="lb">${esc(t)}</span><span class="tb"><i style="width:${Math.min(100, y)}%"></i></span><span>${f1(y)}%</span></div>`).join('') || '<div class="empty">3% 이상 테마 없음</div>'}</div></div>`;
}
function holdingCompare(A, B) {
  const key = h => h[0] || h[1], am = new Map(A.hd.map(h => [key(h), h])), bm = new Map(B.hd.map(h => [key(h), h]));
  const only = (x, other) => x.hd.filter(h => !other.has(key(h))).sort((p, q) => q[2] - p[2]);
  const oa = only(A, bm), ob = only(B, am), sum = l => l.reduce((s, h) => s + h[2], 0);
  const both = A.hd.filter(h => bm.has(key(h))).map(h => [h, bm.get(key(h))]).sort((x, y) => Math.min(y[0][2], y[1][2]) - Math.min(x[0][2], x[1][2]));
  const name = h => h[0] ? `<a href="#/co/${h[0]}">${esc(h[1])}</a>` : `<span>${esc(h[1])}</span>`;
  const items = (l, row) => !l.length ? '<p class="cnone">해당 종목 없음</p>'
    : `<ul>${l.slice(0, 6).map(row).join('')}</ul>${l.length > 6 ? `<details><summary>외 ${l.length - 6}종목</summary><ul>${l.slice(6).map(row).join('')}</ul></details>` : ''}`;
  const one = k => h => `<li>${name(h)}<b class="${k}">${f1(h[2])}%</b></li>`;
  return `<div class="hs"><div class="sh"><b>담은 종목 비교</b><span class="sd">한쪽에만 있는 종목과 함께 담은 종목</span></div>
    <div class="c3">
    <div><h3><span class="a">A에만</span><small>비중 ${f0(sum(oa))}%</small></h3>${items(oa, one('a'))}</div>
    <div class="both"><h3><span>둘 다</span><small>A · B 비중</small></h3>${items(both, ([x, y]) => `<li>${name(x)}<b><em class="a">${f1(x[2])}</em> · <em class="b">${f1(y[2])}</em></b></li>`)}</div>
    <div><h3><span class="b">B에만</span><small>비중 ${f0(sum(ob))}%</small></h3>${items(ob, one('b'))}</div></div></div>`;
}

/* ⑤ 유사 ETF: 넓은 창에서는 본문 오른쪽 바깥, 좁으면 사업 라인 표 아래 */
const simBy = (code, k) => [...similar(code)].sort((a, b) => b[k] - a[k]);
const SIM = {ho: ['같은 종목', '같은 종목을 많이 담은 순'], th: ['같은 사업', '테마별 매출 구성이 겹치는 순. 종목이 달라도 매출 구성이 같으면 사실상 비슷한 상품입니다.']};
function renderSimilar(e) {
  const k = state.simBy, sim = simBy(e.code, k).slice(0, 6);
  const own = e.groups.filter(g => !g.na), noPur = own.length > 0 && own.every(noData);
  const main = own.slice().sort((a, b) => gpur(b) - gpur(a))[0];
  const sub = x => {
    if (noPur) { const t = Object.entries(x.lines).filter(([n]) => n !== '기타').sort((a, b) => b[1].v - a[1].v)[0]; return t ? `가장 큰 테마 ${esc(t[0])} ${f0(t[1].v)}%` : '-'; }
    if (!main) return '';
    const g = x.groups.find(y => !y.na && y.group === main.group);
    return `${esc(main.group)} 순도 ${g && !noData(g) ? f0(gpur(g)) + '%' : '–'}`;
  };
  $('#similar').innerHTML = `<div class="sin"><h2>유사 ETF</h2>
    <div class="stabs">${Object.entries(SIM).map(([v, [label]]) => `<button type="button" data-by="${v}" aria-pressed="${v === k}">${label}</button>`).join('')}</div>
    <p class="sdesc">${SIM[k][1]}</p>
    <ul>${sim.map(s => `<li><a href="#/etf/${s.e.code}"><span class="lgc">${lg(s.e.name, 26)}</span><span class="snm"><b>${esc(s.e.name)}</b><small>${sub(s.e)}</small></span><strong>${f0(s[k])}%</strong></a></li>`).join('')}</ul>
    <a class="scmp" href="#/compare/${e.code}/${sim[0].e.code}">이 ETF와 비교하기 ▸</a></div>`;
  $('#similar .sin').style.top = $('header.top').offsetHeight + 12 + 'px';
  document.querySelectorAll('#similar [data-by]').forEach(b => b.onclick = () => { state.simBy = b.dataset.by; renderSimilar(e); $(`#similar [data-by="${state.simBy}"]`).focus({preventScroll: true}); });
}

/* 구성 종목 표: 이 ETF에서 실제로 가장 긴 종목 이름 · 비중 칸 · 가장 긴 태그 줄을 재서,
   종목 끝~표방 테마 기여 사이에서 그것들을 뺀 공백을 세 곳(종목 뒤 · 비중 뒤 · 태그 뒤)에 똑같이 나눈다.
   들어갈 자리가 모자라거나 표가 좁으면(폰 등) 기본 칸 폭을 쓴다. */
function layoutHoldings() {
  const t = document.querySelector('#holdings table'); if (!t) return;
  const cols = t.querySelectorAll('colgroup col'), box = $('#holdings'), cs = getComputedStyle(box);
  if (!t.dataset.w) t.dataset.w = JSON.stringify([...cols].map(c => c.style.width));
  const def = () => { JSON.parse(t.dataset.w).forEach((w, i) => cols[i].style.width = w); t.classList.remove('sp'); };
  def();
  const rows = [...t.querySelectorAll('tr.hrow')]; if (!rows.length) return;
  const W = box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), p = parseFloat(getComputedStyle(rows[0].cells[1]).paddingLeft) || 8;
  const span = cell => { const r = document.createRange(); r.selectNodeContents(cell); return r.getBoundingClientRect().width; };
  t.classList.add('nw');
  let N = 0, Ww = 0; rows.forEach(tr => { N = Math.max(N, span(tr.cells[1])); Ww = Math.max(Ww, span(tr.cells[3])); });
  t.classList.remove('nw');
  let T = 0; rows.forEach(tr => { const ts = [...tr.querySelectorAll('.tagp,.tagm')]; if (ts.length) T = Math.max(T, ts.reduce((a, e) => a + e.getBoundingClientRect().width, 0) + 4 * (ts.length - 1)); });
  N = Math.min(Math.max(Math.ceil(N) + 2, 100), 240); Ww = Math.ceil(Ww) + 2; T = Math.ceil(T) + 3;
  const B = 70, rest = 74 + 54 + 58, fixed = 60 + (N + 2 * p) + (B + 2 * p) + (Ww + 2 * p) + (T + 2 * p) + rest, x = (W - fixed) / 3;
  if (x < 8) return;
  [60, N + 2 * p + x, B + 2 * p, Ww + 2 * p + x, T + 2 * p + x, 74, 54, 58].forEach((w, i) => cols[i].style.width = w.toFixed(1) + 'px');
  t.style.setProperty('--g', (p + x).toFixed(1) + 'px'); t.classList.add('sp');
}
let hwTimer = 0; window.addEventListener('resize', () => { clearTimeout(hwTimer); hwTimer = setTimeout(layoutHoldings, 80); });

/* 테마 태그를 순서(첫 번째, 두 번째…)별로 가장 긴 것에 맞춰 세로로 줄을 맞춘다 */
function alignTags() {
  const cells = [...document.querySelectorAll('#holdings td.tg')].map(td => [...td.querySelectorAll('.tagp')]);
  for (let i = 0; cells.some(c => c[i]); i++) {
    const col = cells.map(c => c[i]).filter(Boolean), w = Math.ceil(Math.max(...col.map(el => el.getBoundingClientRect().width)));
    col.forEach(el => { el.style.minWidth = w + 'px'; el.style.textAlign = 'center'; });
  }
}

/* ⑥-b 종목 편입 이유 카드 (고정 문장 틀에 DB 값을 채운다. AI·서버 없음) */
let whyKey = null;
const josaGa = n => { const c = String(n).trim().slice(-1).charCodeAt(0); return c >= 0xAC00 && c <= 0xD7A3 && (c - 0xAC00) % 28 ? '이' : '가'; };
const josaRo = n => { const c = String(n).trim().slice(-1).charCodeAt(0), j = c >= 0xAC00 && c <= 0xD7A3 ? (c - 0xAC00) % 28 : 0; return j && j !== 8 ? '으로' : '로'; };
const NWORD = {'IT/소프트웨어': '소프트웨어', '화학/철강': '철강', '게임/미디어': '게임', '바이오/헬스케어': '바이오'};
// 기사 검색용 단어(태그 이름은 그대로 둔다). 표에 없으면 '(기타)'를 빼고 '/' 앞 단어를 쓴다.
const newsWord = t => NWORD[t] || t.replace('(기타)', '').split('/')[0];
/* 기사 검색용 핵심어: ETF 이름에서 운용사 이름과 일반어를 빼고 남은 말(기사 내용은 보지 않는다). 비면 태그 이름을 쓴다.
   규칙: ① 운용사 접두어 제거 ② 'TOP10·액티브·고정·커버드콜·코리아·한국·K·Fn·200·산업·테마·밸류체인·소부장·핵심·플러스' 등 일반어 제거
        ③ '휴머노이드로봇'은 '휴머노이드'로 ④ AI·ESS·SMR·ESG·HBM·CDMO는 앞뒤 띄우기 ⑤ '&'는 공백으로, 최대 3단어 */
const ETF_BRAND = /^(KODEX|TIGER|ACE|RISE|SOL|PLUS|HANARO|KIWOOM|1Q|WON|TIME|KoAct|BNK|MIDAS|DS|FOCUS|UNICORN|DAISHIN|IBK|마이티|에셋플러스)\s+/;
const ETF_GENERIC = [/TOP\s?\d+(플러스|\+)?/g, /액티브/g, /고정/g, /커버드콜/g, /위클리/g, /타겟/g, /코리아/g, /한국/g, /K-(?!POP)(?=\S)/g, /(?<![A-Za-z])K(?=[가-힣])/g, /Fn/g, /iSelect/g, /코스닥150/g, /200/g, /산업/g, /테마/g, /밸류체인/g, /소부장/g, /핵심/g, /플러스/g, /Plus/gi, /(?<=소재)10/g, /전략/g, /주도주/g, /\bTR\b/g, /ETF/g, /MZ/g];
function etfKeyword(name, fallback) {
  let t = String(name || '').replace(ETF_BRAND, '');
  ETF_GENERIC.forEach(re => { t = t.replace(re, ' '); });
  t = t.replace(/&/g, ' ').replace('휴머노이드로봇', '휴머노이드').replace(/(AI|ESS|SMR|ESG|HBM|CDMO)/g, ' $1 ').replace(/[+\-]/g, ' ');
  const w = t.split(/\s+/).filter(Boolean).slice(0, 3).join(' ');
  return w || fallback || '';
}
// 핵심어는 테마 단어보다 제목에 회사명 있는 테마 기사가 많은 것이 확인된 조합에만 쓴다(서로 다른 종목으로 두 번 비교, AI 채점, 2026-12).
// 'ETF 핵심어|테마 단어'. 목록에 없으면 테마 단어로 검색한다.
const KW_VERIFIED = new Set(['메타버스|소프트웨어', '수소경제|신재생에너지', '골프|여행', '전고체배터리 실리콘음극재|2차전지', '은행고배당|금융', 'e커머스|소프트웨어', '자율주행|자동차', '친환경조선해운|조선', 'HBM 반도체|반도체', '휴머노이드|로봇', 'AI 로봇|AI', '배터리 리사이클링|2차전지', '전기 수소차|신재생에너지']);
function whyCard(e, gs, h, i) {
  const decl = new Set(includedThemes(gs)), dn = [...decl].join('·') || '표방 테마', s = SEL[e.code];
  const rk = i + 1, n = e.hd.length, w = h[2], word = gs[0] ? newsWord(gs[0].group) : '', k = etfKeyword(e.name, word), kw = KW_VERIFIED.has(`${k}|${word}`) ? k : word;
  const contrib = h[5].filter(t => decl.has(t[0])).reduce((a, t) => a + t[1] + ALPHA * t[2], 0);
  const tg = h[5].map(t => [t[0], t[1] + t[2] + t[3]]).filter(t => t[1] > 0).sort((a, b) => b[1] - a[1]);
  const sum = tg.reduce((a, t) => a + t[1], 0) || 1, nodata = h[4] === 1 || !tg.length;
  const pick = s && s.pick ? String(s.pick).replace(/\s+/g, ' ').trim() : '';
  const how = s ? `${s.idx ? `<b>${esc(s.idx)}</b>를 따르는 ETF입니다. ` : ''}${pick ? `종목 선정: ${esc(pick.length > 110 ? pick.slice(0, 110) + '…' : pick)} ` : ''}<a class="wl" href="#" data-rules="1">위 선정 규칙 카드에서 전체 규칙 보기 →</a>` : '이 ETF의 선정 규칙 데이터가 아직 없습니다.';
  const pos = `이 종목의 비중은 <b>${f2(w)}%</b>로 ${n}개 종목 중 <b>${rk}번째</b>로 큽니다.${s && s.cap_pct && !s.cap_complex && w >= s.cap_pct - 0.01 ? ` 종목당 상한(${f0(s.cap_pct)}%)에 닿아 있습니다.` : ''}`;
  const col = t => decl.has(t) ? 'var(--direct)' : t === '기타' ? 'var(--unc)' : ['var(--other)', '#9aa7b8'][tg.findIndex(x => x[0] === t) % 2];
  const tagTxt = t => decl.has(t) ? `<span class="wg ok">${esc(t)} · 표방 테마</span>` : t === '기타' ? '<span class="wg u">분류 안 됨</span>' : `<span class="wg">${esc(t)} · ${esc(dn)} 아님</span>`;
  const seg = nodata ? '<div class="wt">부문 매출 데이터가 없어 이 종목의 테마 비중을 확인하지 못했습니다.</div>'
    : `<div class="wbar">${tg.map(t => `<i style="width:${t[1] / sum * 100}%;background:${col(t[0])}"></i>`).join('')}</div>
      <div class="wr">${tg.slice(0, 5).map(t => `<span><span class="wc" style="background:${col(t[0])}"></span>${esc(t[0])} <b>${f0(t[1] / sum * 100)}%</b>${tagTxt(t[0])}</span>`).join('')}</div>`;
  const res = nodata ? `<div class="wv">이 종목은 순도 계산에서 <b>미확인</b>으로 처리됩니다(미확인 ${f2(h[3])}%p). 비중은 ${f2(w)}%지만 ${esc(dn)} 매출 여부를 알 수 없습니다.</div>`
    : contrib < 0.005 ? `<div class="wv">순도 계산에서 이 종목의 ${esc(dn)} 기여는 <b>0%p</b>입니다. 비중은 ${f2(w)}%지만 ${esc(dn)}${josaRo(dn)} 분류되는 매출이 공시에 없습니다.</div>`
    : `<div class="wv good">순도 계산에서 이 종목의 ${esc(dn)} 기여는 <b>${f2(contrib)}%p</b>입니다(비중 ${f2(w)}% × ${esc(dn)} 매출 ${f0(contrib / w * 100)}%).</div>`;
  const evc = EV.cos[h[0]], sgs = evc ? (evc.segs || []).filter(x => x.r > 0 && x.w) : [], stot = sgs.reduce((a, x) => a + x.r, 0) || 1;
  const biz = sgs.slice().sort((a, b) => b.r - a.r).slice(0, 2).map(x => `<li><b>${esc(x.n)}</b> · 매출의 ${f0(x.ratio * 100)}% — ${esc(String(x.w).replace(/\s+/g, ' ').trim())}</li>`).join('');
  const factsTxt = `${e.name}. ${s && s.idx ? `따르는 지수: ${s.idx}. ` : ''}${pick ? `종목 선정 규칙: ${pick.slice(0, 420)}. ` : ''}종목: ${h[1]}, 비중 ${f2(w)}%, ${rk}위. 매출 구성: ${nodata ? '확인 못 함' : tg.slice(0, 4).map(t => t[0] + ' ' + f0(t[1] / sum * 100) + '%').join(', ')}. 이 ETF 테마(${dn}) 매출 기여: ${nodata ? '확인 못 함' : contrib < 0.005 ? '0%p(테마로 분류되는 매출 없음)' : f2(contrib) + '%p'}. ${sgs.length ? '공시 주요 사업: ' + sgs.slice().sort((p, q) => q.r - p.r).slice(0, 2).map(x => `${x.n} ${f0(x.ratio * 100)}% — ${String(x.w).replace(/\s+/g, ' ').trim().slice(0, 160)}`).join(' / ') : ''}`;
  const bizHtml = biz ? `<div class="ws">③ 공시에서 확인되는 주요 사업</div><ul class="wnt wq">${biz}</ul><div class="wt dim2">매출이 큰 부문 두 곳입니다. 부문 설명은 공시 문장을 바탕으로 AI가 쓴 분류 사유(검증 전 초안)이며, 원문 발췌는 아래 버튼에서 볼 수 있습니다.</div>` : '';
  return `<div class="why"><div class="wh"><b>${esc(h[1])}${josaGa(h[1])} 이 ETF에 들어 있는 이유</b><span class="wb">비중 ${f2(w)}% · ${rk}위</span></div>
    <div class="ws">① 이 종목이 편입된 방식</div><div class="wt">${how}<br>${pos}</div>
    <div class="ws">② 이 회사의 매출 구성${EV.cos[h[0]] && EV.cos[h[0]].per ? ` (${esc(EV.cos[h[0]].per)} 기준)` : ''}</div>${seg}${res}
    ${bizHtml}<div class="ws">${biz ? '④' : '③'} 이 설명으로 알 수 없는 것</div><ul class="wnt"><li>이 종목이 선정 단계에서 어떤 점수·판단을 받았는지: 지수 제공사가 계산하며 공개되지 않았거나 이 서비스 DB에 없습니다.</li><li>매출에 잡히지 않는 사업 연결(지분 투자, 연구개발 등): 이 서비스는 공시 매출만 반영합니다.</li></ul>
    <div class="wnews" data-name="${esc(h[1])}"><button type="button" class="wnb" data-sort="date" data-news="${esc(h[1])}">이 회사 최신 기사 ▸</button> ${gs[0] ? `<button type="button" class="wnb" data-th="${esc(kw)}" data-news="${esc(h[1] + ' ' + kw)}">'${esc(kw)}' 관련 기사 ▸</button>` : ''}<span class="wnh">누를 때만 불러오며, 제목에 회사명이 있는 기사만 보여줍니다. 최신 기사는 최신순, 핵심어 기사는 ETF 이름에서 뽑은 말을 붙여 관련도순으로 찾습니다</span><div class="wnl" aria-live="polite"></div></div>
    ${EV.cos[h[0]] ? `<div class="wx"><a class="wbt" href="#" data-ev="${h[0]}" data-etf="${e.code}">공시 원문 · 부문별 분류 사유 보기 ▸</a></div>` : ''}</div>`;
}

/* ⑥ Top holdings */
function renderHoldings(e, gs, focus) {
  if (whyKey && !whyKey.startsWith(e.code + '|')) whyKey = null;
  const decl = new Set(includedThemes(gs)), mx = e.hd[0] ? e.hd[0][2] : 1;
  $('#holdings').innerHTML = `<h2>구성 종목<small>${e.hd.length}개 · 비중순 · ‘이유’를 누르면 편입 설명이 펼쳐집니다</small></h2>
    <table class="fx"><colgroup><col style="width:66px"><col style="width:17%"><col style="width:8%"><col style="width:68px"><col><col style="width:84px"><col style="width:64px"><col style="width:62px"></colgroup><thead><tr><th></th><th>종목</th><th>비중</th><th class="n"></th><th>테마 태그</th><th class="n">표방 테마 기여 %p</th><th class="n">미확인 %p</th><th></th></tr></thead><tbody>
    ${e.hd.map((h, i) => { const contrib = h[5].filter(t => decl.has(t[0])).reduce((s, t) => s + t[1] + ALPHA * t[2], 0);
      const tga = h[5].filter(t => t[1] + t[2] + t[3] > 0), tg = tga.slice(0, 3), more = tga.slice(3), on = whyKey === e.code + '|' + i;
      return `<tr class="hrow${on ? ' on' : ''}" data-why="${i}"><td class="wy1"><button type="button" class="whyb" aria-expanded="${on}">이유 ${on ? '▴' : '▾'}</button></td><td>${h[0] ? `<a class="l" href="#/co/${h[0]}"><b>${esc(h[1])}</b></a>` : `<b>${esc(h[1])}</b>`} <span class="mono">${h[0] || ''}</span></td>
      <td style="width:110px"><div class="bar"><i style="width:${h[2] / mx * 100}%"></i></div></td><td class="n">${f2(h[2])}%</td>
      <td class="tg">${tg.map(t => `<span class="tagp" style="${decl.has(t[0]) ? 'background:var(--teal-d);color:#fff' : ''}">${esc(t[0])} ${f0((t[1] + t[2] + t[3]) / h[2] * 100)}%</span>`).join('') + (more.length ? `<span class="tagm" title="${esc(more.map(t => t[0] + ' ' + f0((t[1] + t[2] + t[3]) / h[2] * 100) + '%').join(', '))}">+${more.length}</span>` : '') || `<span class="note">${h[4] === 1 ? '매출 데이터 없음' : '일부 부문 미분류'}</span>`}</td>
      <td class="n">${f2(contrib)}</td><td class="n" style="${h[3] / h[2] > .3 ? 'color:var(--bad)' : ''}">${f2(h[3])}</td><td class="n">${EV.cos[h[0]] ? `<a class="l" href="#" data-ev="${h[0]}" data-etf="${e.code}">근거 ▸</a>` : ''}</td></tr>${on ? `<tr class="whyr"><td colspan="8">${whyCard(e, gs, h, i)}</td></tr>` : ''}`; }).join('')}</tbody></table>
    <p class="note">종목 줄이나 '이유 ▾'를 누르면 그 종목이 이 ETF에 들어 있는 이유가 펼쳐집니다. '근거 ▸'는 매출 출처, DART 공시 링크, 부문별 분류 사유 팝업을 엽니다. 테마 태그 옆 숫자는 그 종목 매출 중 해당 테마의 비율입니다. 진한 태그가 표방 테마입니다.</p>`;
  alignTags(); layoutHoldings();
  document.querySelectorAll('#holdings tr.hrow').forEach(tr => tr.onclick = ev => {
    if (ev.target.closest('a')) return;
    const k = e.code + '|' + tr.dataset.why; whyKey = whyKey === k ? null : k; renderHoldings(e, gs, tr.dataset.why);
  });
  const newsList = (items, q, name) => items.length ? `<ul>${items.map((x, k) => `<li><span class="rn">[${k + 1}]</span> <a href="${esc(x.link)}" target="_blank" rel="noopener noreferrer">${esc(x.title)}</a><span class="m">${esc(x.source || '매체 미상')}${x.date ? ' · ' + esc(x.date) : ''}</span>${x.desc ? `<span class="ds">${esc(x.desc)}</span>` : ''}</li>`).join('')}</ul><div class="src">검색어 "${esc(q)}" · 검색 결과 제공: 네이버 검색. 제목에 "${esc(name)}"(한글 이름·약칭 포함)이(가) 있는 기사만 고르고(같은 이름의 다른 대상은 제외) 비슷한 기사는 하나만 남기며 주가·행사 소식, 여러 종목 나열 기사, 6개월 지난 기사는 뒤로 미뤄 제목·원문 링크·발췌문을 표시하며 저장하지 않습니다. 기사 내용은 각 언론사에 있습니다. 이 종목이 이 ETF에 편입된 이유를 직접 설명하는 기사가 아닐 수 있습니다.</div>` : `<div class="wt">검색 결과 중 제목에 "${esc(name)}"이(가) 있는 기사가 없습니다.</div>`;
  document.querySelectorAll('#holdings .why .wnb').forEach(b => b.onclick = async ev => {
    ev.stopPropagation(); const wrap = b.closest('.wnews'), box = wrap.querySelector('.wnl'), q = b.dataset.news;
    wrap.querySelectorAll('.wnb').forEach(x => x.classList.toggle('on', x === b));
    b.disabled = true; box.innerHTML = '<div class="wt">불러오는 중…</div>';
    try {
      const r = await fetch('/api/news?q=' + encodeURIComponent(q) + '&name=' + encodeURIComponent(wrap.dataset.name) + (b.dataset.sort ? '&sort=' + b.dataset.sort : '')), j = await r.json();
      if (!r.ok) throw new Error(j.error || '실패');
      box.innerHTML = newsList(j.items, j.q || q, wrap.dataset.name);
    } catch (err) { box.innerHTML = '<div class="wt">기사를 불러오지 못했습니다. ' + esc(err.message || '') + '</div>'; }
    b.disabled = false;
  });
  document.querySelectorAll('#holdings a[data-rules]').forEach(a => a.onclick = ev => { ev.preventDefault(); $('#rules').scrollIntoView({behavior: 'smooth', block: 'start'}); });
  if (focus != null) $(`#holdings tr.hrow[data-why="${focus}"] .whyb`)?.focus({preventScroll: true});
}


/* ---------- 종목 페이지 (종목 → ETF 역검색) ---------- */
let coAll = false;
function companyPage(code) {
  const c = CO[code], ev = EV.cos[code];
  if (!c) { $('#app').innerHTML = `<div class="crumb"><a href="#/">ETF 탐색기</a></div><h1>종목을 찾을 수 없습니다</h1><p class="lead">${esc(code)} 를 편입한 ETF가 없습니다.</p>`; return; }
  const hs = c.hs.slice().sort((a, b) => b.h[2] - a.h[2]);
  const ws = hs.map(x => x.h[2]);
  // 테마별 매출 비중: 가장 비중이 큰 ETF 행의 태그(종목 고유 값) ÷ 비중
  const top = hs[0].h, tags = top[5].map(t => [t[0], (t[1] + t[2] + t[3]) / top[2] * 100, t[1] / top[2] * 100, t[2] / top[2] * 100]).filter(t => t[1] > 0.05).sort((a, b) => b[1] - a[1]);
  const unk = top[4] === 1;
  const lead = tags[0];
  const rowsE = hs.map(({e, h}) => { const gs = e.groups.filter(g => !g.na), decl = new Set(includedThemes(gs));
    const mine = h[5].filter(t => decl.has(t[0])).reduce((s, t) => s + t[1] + ALPHA * t[2], 0);
    const g = gs.length === 1 ? gs[0] : null, pur = g ? gpur(g) : null;   // 복합 ETF는 그룹별 계산이라 비율을 내지 않음
    const miss = gs.length > 0 && gs.every(noData);   // ETF 의 순도를 하나도 모르면 기여도 '–'
    return {e, w: h[2], mine, miss, share: !g || miss ? null : pur > 0 && g.stock_pct ? mine / (pur / 100 * g.stock_pct) * 100 : 0, groups: gs.map(g => g.group).join('·')}; });
  const shown = coAll ? rowsE : rowsE.slice(0, 30);
  const maxw = Math.max(...ws) || 1;
  $('#app').innerHTML = `<div class="crumb"><a href="#/">ETF 탐색기</a> / 종목</div>
  <h1>${esc(c.name)} <small class="mono">${code}</small></h1>
  <div class="meta">${ev ? `<span class="pill">매출 출처 ${esc(SRC[ev.src] || ev.src || '-')}</span><span class="pill">${esc(ev.per || '-')} ${esc(ev.pb || '')} 기준</span>${ev.rcp ? `<a class="l" href="${rcpUrl(ev.rcp)}" target="_blank" rel="noopener">DART 원문 ↗</a>` : ''}` : '<span class="pill">부문 매출 데이터 없음</span>'}</div>
  <div class="kpis">
    <div class="kpi hl"><b>${hs.length}개</b><span>이 종목을 담은 ETF</span></div>
    <div class="kpi"><b>${f2(Math.max(...ws))}%</b><span>최대 편입 비중 · ${esc(hs[0].e.name)}</span></div>
    <div class="kpi"><b>${f2(median(ws))}%</b><span>편입 비중 중앙값</span></div>
    <div class="kpi"><b>${lead ? esc(lead[0]) + ' ' + f0(lead[1]) + '%' : '미확인'}</b><span>${lead ? '매출이 가장 큰 테마' : unk ? '부문 매출 데이터 없음' : '일부 부문 미분류'}</span></div></div>
  <div class="grid2b">
  <div class="card"><h2>매출은 어떤 테마인가</h2><p class="lead desc">회사 매출을 사업 부문별로 나눠 테마를 붙인 결과입니다. 이 종목이 순도에 얼마나 기여하는지의 출발점입니다.</p>
    ${tags.length ? `<div style="margin-bottom:10px">${tags.map(t => `<span class="tagp">${esc(t[0])} ${f0(t[1])}%${t[3] > 0.5 ? ` <span class="note" style="margin:0">(직접 ${f0(t[2])} · 부분 ${f0(t[3])})</span>` : ''}</span>`).join('')}</div>` : '<p class="note">테마로 분류된 매출이 없습니다.</p>'}
    ${ev && ev.segs.length ? `<table class="fx"><colgroup><col style="width:26%"><col style="width:96px"><col><col style="width:112px"><col style="width:70px"></colgroup><thead><tr><th>부문</th><th class="n">매출</th><th>테마</th><th>검증</th><th></th></tr></thead><tbody>
      ${ev.segs.map(x => `<tr><td>${esc(x.n)}</td><td class="n">${ev.currency === 'KRW' ? krw(x.r) : esc(x.r?.toLocaleString() || '–') + ' ' + esc(ev.currency)}</td><td>${x.t ? `<span class="tagp">${esc(x.t)}${RELK[x.l] ? ' · ' + RELK[x.l] : ''}</span>` : '<span class="note">미분류</span>'}</td><td>${isFin(ev) ? ruleBadge : verBadge(x.v)}</td>
        <td class="n"><a class="l" href="#" data-ev="${code}" data-seg="${esc(x.n)}">근거 ▸</a></td></tr>`).join('')}</tbody></table>`
      : '<p class="note">부문별 매출이 확보되지 않아 이 종목은 모든 ETF에서 순도 <b>미확인</b>으로 처리됩니다.</p>'}
    <p class="note">${isFin(ev) ? '사업부 태그가 없는 금융사는 전사 기준으로 분류합니다.' : '분류는 AI 초안이며 대부분 사람 검증 전입니다.'}</p></div>
  <div class="card"><h2>한눈에</h2><p class="lead desc">같은 종목이라도 ETF마다 순도에 미치는 영향이 다릅니다.</p>
    ${(() => { const m = rowsE.filter(r => r.mine > 0).sort((a, b) => b.mine - a.mine)[0];
      const n0 = rowsE.filter(r => r.mine > 0).length;
      return `<div class="it" style="padding:6px 0"><b>${n0}개</b> ETF에서 표방 테마 순도에 기여합니다.</div>` +
        (m ? `<div class="it" style="padding:6px 0;border-top:1px solid var(--line)">기여가 가장 큰 ETF<br><a class="l" href="#/etf/${m.e.code}"><b>${esc(m.e.name)}</b></a> · ${f2(m.mine)}%p${m.share != null ? ` (그 ETF 순도의 ${f0(m.share)}%)` : ''}</div>` : '');
    })()}
    <div class="it" style="padding:6px 0;border-top:1px solid var(--line)">편입 비중 분포<br><span class="note" style="margin:0">${f2(Math.min(...ws))}% ~ ${f2(Math.max(...ws))}% · 1% 이상 담은 ETF ${ws.filter(w => w >= 1).length}개 · 10% 이상 ${ws.filter(w => w >= 10).length}개</span></div></div>
  </div>
  <div class="card"><h2>이 종목을 담은 ETF</h2><p class="lead">편입 비중 순. '표방 테마 기여'는 그 ETF가 내세운 테마로 이 종목이 만들어내는 순도(%p)입니다.</p>
    <table class="fx"><colgroup><col style="width:36%"><col style="width:16%"><col><col style="width:92px"><col style="width:110px"><col style="width:96px"></colgroup><thead><tr><th>ETF</th><th>표방 테마</th><th></th><th class="n">편입 비중</th><th class="n">표방 테마 기여 %p</th><th class="n">그 ETF 순도의</th></tr></thead><tbody>
    ${shown.map(r => `<tr><td><a class="l" href="#/etf/${r.e.code}"><b>${esc(r.e.name)}</b></a> <span class="mono">${r.e.code}</span></td><td>${esc(r.groups)}</td>
      <td style="width:110px"><div class="bar"><i style="width:${r.w / maxw * 100}%"></i></div></td><td class="n">${f2(r.w)}%</td><td class="n">${r.miss ? '–' : f2(r.mine)}</td><td class="n">${r.share != null ? f0(r.share) + '%' : '–'}</td></tr>`).join('')}</tbody></table>
    ${rowsE.length > 30 ? `<p style="margin:10px 0 0"><button class="btn" id="coMore">${coAll ? '상위 30개만 보기' : `전체 ${rowsE.length}개 보기`}</button></p>` : ''}
    <p class="note">'그 ETF 순도의'는 단일 테마 ETF에서만 표시합니다(복합 ETF는 테마 그룹별로 따로 계산하므로 –). 기여는 표방 테마 전체 그룹의 합입니다.</p></div>`;
  const b = $('#coMore'); if (b) b.onclick = () => { coAll = !coAll; companyPage(code); };
}

/* ---------- 내 ETF 점검 ---------- */
let MY = (() => { try {   // 금액은 원 단위로 저장(예전 'myEtfs'는 만원 단위여서 한 번만 ×10000 으로 옮긴다)
  let v = localStorage.getItem('myEtfsW'); v = v != null ? JSON.parse(v) : JSON.parse(localStorage.getItem('myEtfs') || '[]').map(x => ({code: x.code, amt: x.amt * 10000}));
  return Array.isArray(v) ? v.filter(x => E[x.code] && x.amt > 0) : []; } catch (e) { return []; } })();
const saveMy = () => { try { localStorage.setItem('myEtfsW', JSON.stringify(MY)); } catch (e) {} };
const numOf = v => parseInt(String(v).replace(/\D/g, '').slice(0, 12) || '0', 10);   // '1,234' → 1234
function fmtNum(el) {   // 입력하는 동안 천 단위 쉼표를 넣고, 커서는 숫자 기준으로 제자리에 둔다
  const pos = el.selectionStart, before = el.value.slice(0, pos).replace(/\D/g, '').length, d = el.value.replace(/\D/g, '').slice(0, 12).replace(/^0+(?=\d)/, '');
  el.value = d ? Number(d).toLocaleString('ko-KR') : '';
  let i = 0, n = 0; while (i < el.value.length && n < before) { if (/\d/.test(el.value[i])) n++; i++; }
  try { el.setSelectionRange(i, i); } catch (e) {}
}
const man = v => Math.round(v).toLocaleString('ko-KR') + '원';
function analyzeMy() {
  const tot = MY.reduce((s, x) => s + x.amt, 0), it = MY.map(x => ({...x, e: E[x.code], f: x.amt / tot}));
  const th = {}, st = {};
  let unc = 0, cash = 0;
  it.forEach(({e, f}) => {
    for (const [k, L] of Object.entries(e.lines)) { const o = th[k] ??= {v: 0, by: []}; o.v += f * L.v; o.by.push([e, f * L.v]); }
    e.hd.forEach(h => { if (!h[0]) return; const o = st[h[0]] ??= {code: h[0], name: h[1], v: 0, by: []}; o.v += f * h[2]; o.by.push([e, h[2]]); });
    unc += f * e.unc; cash += f * e.cash;
  });
  const pairs = [];
  for (let i = 0; i < it.length; i++) for (let j = i + 1; j < it.length; j++) { const o = overlap(it[i].e, it[j].e); pairs.push({a: it[i].e, b: it[j].e, ...o}); }
  return {tot, it, th, st, unc, cash, pairs};
}
function myPage() {
  const A = MY.length ? analyzeMy() : null;
  const form = `<div class="hs card"><div class="sh"><b>보유 ETF 입력</b><span class="sd">보유한 ETF와 평가금액(원)을 넣으면 합친 실제 테마 노출과 중복을 계산합니다</span></div><p class="note" style="margin:0 0 10px">입력값은 이 브라우저에만 저장되며 서버로 보내지 않습니다.</p>
    <div class="myf"><input id="myE" list="myDl" placeholder="ETF 이름 또는 코드" style="width:280px" autocomplete="off"><datalist id="myDl">${list.map(e => `<option value="${e.code} ${esc(e.name)}">`).join('')}</datalist>
      <input id="myA" type="text" inputmode="numeric" autocomplete="off" placeholder="금액(원)" style="width:150px"><button class="btn" id="myAdd">추가</button>
      <button class="btn" id="myEx">예시 불러오기</button>${MY.length ? '<button class="btn" id="myClr">모두 지우기</button>' : ''}</div><div class="note" id="myMsg" style="min-height:18px"></div>
    ${MY.length ? `<table class="fx my"><colgroup><col style="width:36%"><col><col style="width:100px"><col style="width:70px"><col style="width:52px"></colgroup><thead><tr><th>ETF</th><th>표방 테마 순도</th><th class="n">금액</th><th class="n">비중</th><th></th></tr></thead><tbody>
    ${A.it.map(({e, amt, f}, i) => { const pu = e.groups.filter(g => !g.na).map(g => `${esc(g.group)} <b>${g.thin && !(g.direct + g.partial) ? '–' : f0(gpur(g)) + '%'}</b>`).join(' · ') || '<span class="note">–</span>'; return `<tr><td><span class="lgi">${lg(e.name, 24)}</span><a class="l" href="#/etf/${e.code}"><b>${esc(e.name)}</b></a> <span class="mono">${e.code}</span><small class="mpu">${pu}</small></td>
      <td>${pu}</td><td class="n">${man(amt)}</td><td class="n">${f1(f * 100)}%</td>
      <td class="n"><button class="xb" data-rm="${i}" aria-label="삭제">✕</button></td></tr>`; }).join('')}</tbody></table>` : ''}</div>`;
  if (!A) { $('#app').innerHTML = `<div class="crumb"><a href="#/">ETF 탐색기</a> / 내 ETF 점검</div><h1>내 ETF 점검</h1><p class="lead">여러 ETF를 함께 들고 있을 때 실제로 어떤 테마에 얼마나 쏠려 있는지 확인합니다.</p>` + form; bindMy(); return; }
  const ths = Object.entries(A.th).filter(([k]) => k !== '기타').sort((a, b) => b[1].v - a[1].v), oth = A.th['기타'] ? A.th['기타'].v : 0;
  const sts = Object.values(A.st).sort((a, b) => b.v - a.v), multi = sts.filter(s => s.by.length >= 2);
  const dup = A.pairs.filter(p => p.th >= 60 || p.ho >= 30).sort((a, b) => b.th - a.th);
  const topT = ths[0], mx = topT ? topT[1].v : 1;
  $('#app').innerHTML = `<div class="crumb"><a href="#/">ETF 탐색기</a> / 내 ETF 점검</div><h1>내 ETF 점검</h1>
  <p class="lead">여러 ETF를 합쳐서 본 실제 노출입니다. 각 ETF의 구성종목을 투자 비중대로 합산했습니다.</p>` + form + `
  <div class="hs"><div class="sh"><b>내 포트폴리오 요약</b><span class="sd">총 금액 · 실제 담은 종목 · 가장 큰 테마 · 미확인 비중</span></div><div class="kpis">
    <div class="kpi hl"><b>${man(A.tot)}</b><span>총 평가금액 · ETF ${A.it.length}개</span></div>
    <div class="kpi"><b>${sts.length}개</b><span>실제 담은 종목 수(중복 제거)</span></div>
    <div class="kpi"><b>${topT ? esc(topT[0]) + ' ' + f0(topT[1].v) + '%' : '–'}</b><span>가장 큰 테마 노출(직접)</span></div>
    <div class="kpi"><b>${f1(A.unc)}%</b><span>매출 미확인 비중</span></div></div></div>
  ${dup.length ? `<div class="hs card"><div class="sh"><b>사실상 겹치는 ETF</b><span class="sd">이름은 달라도 테마 구성이나 종목이 비슷한 조합 — 분산 효과가 기대보다 작을 수 있습니다</span></div>
    ${dup.slice(0, 8).map(p => `<div class="alert"><b>${esc(p.a.name)}</b> ↔ <b>${esc(p.b.name)}</b><br><span class="note" style="margin:0">테마 겹침 ${f0(p.th)}% · 종목 겹침 ${f0(p.ho)}%</span></div>`).join('')}</div>` : ''}
  <div class="grid2b">
  <div class="hs card"><div class="sh"><b>합친 테마 노출</b><span class="sd">보유 금액 기준 테마별 매출 노출</span></div><p class="lead">보유 금액 기준으로 환산한 테마별 매출 노출입니다. <b>직접 연관 매출을 더한 값</b>입니다. 오른쪽에는 기여가 큰 ETF와 그 기여(%p)를 적었습니다.</p>
    <table class="fx fxs"><colgroup><col style="width:120px"><col style="width:22%"><col style="width:64px"><col></colgroup><tbody>${ths.slice(0, 10).map(([k, o]) => `<tr><td style="width:120px"><b>${esc(k)}</b></td><td><div class="bar"><i style="width:${o.v / mx * 100}%"></i></div></td><td class="n" style="width:60px">${f1(o.v)}%</td>
      <td class="note" style="margin:0">${o.by.filter(x => x[1] >= 0.05).sort((a, b) => b[1] - a[1]).slice(0, 2).map(([e, v]) => `${esc(e.name.length > 12 ? e.name.slice(0, 12) + '…' : e.name)} ${f1(v)}`).join(' · ')}</td></tr>`).join('')}
      ${ths.length > 10 ? `<tr><td>그 밖의 테마 (${ths.length - 10})</td><td></td><td class="n">${f1(ths.slice(10).reduce((q, x) => q + x[1].v, 0))}%</td><td></td></tr>` : ''}
      <tr><td>다른 테마(기타)</td><td></td><td class="n">${f1(oth)}%</td><td></td></tr><tr><td>매출 미확인</td><td></td><td class="n">${f1(A.unc)}%</td><td></td></tr><tr><td>현금·기타${A.cash < -0.05 ? '<small>비중 합 100% 초과</small>' : ''}</td><td></td><td class="n">${f1(A.cash)}%</td><td></td></tr></tbody></table></div>
  <div class="hs card"><div class="sh"><b>여러 ETF에 걸쳐 담긴 종목</b><span class="sd">내 포트폴리오에서 실제로 차지하는 비중 순</span></div>
    ${multi.length ? `<table class="fx fxs"><colgroup><col><col style="width:80px"><col style="width:100px"></colgroup><thead><tr><th>종목</th><th class="n">ETF 수</th><th class="n">합산 비중</th></tr></thead><tbody>${multi.slice(0, 10).map(s => `<tr><td><a class="l" href="#/co/${s.code}">${esc(s.name)}</a></td><td class="n">${s.by.length}</td><td class="n">${f2(s.v)}%</td></tr>`).join('')}</tbody></table>`
      : '<p class="note">두 개 이상의 ETF에 함께 담긴 종목이 없습니다.</p>'}
    <p class="note" style="margin-top:10px">전체 최대 종목: ${sts[0] ? `<a class="l" href="#/co/${sts[0].code}">${esc(sts[0].name)}</a> ${f2(sts[0].v)}%` : '–'}</p></div></div>
  <p class="note">테마 노출은 기업 매출의 부문별 AI 분류 초안을 기반으로 한 추정치이며 투자 권유가 아닙니다. 매출 데이터가 없는 종목은 미확인으로 표시합니다.</p>`;
  bindMy();
}
function bindMy() {
  const msg = t => { const m = $('#myMsg'); if (m) m.textContent = t; };
  const add = refocus => {
    const raw = $('#myE').value.trim(), amt = numOf($('#myA').value);
    const code = (raw.match(/^[0-9A-Za-z]{6}\b/) || [''])[0].toUpperCase();
    const hit = E[code] ? code : (list.find(e => e.name === raw) || {}).code;
    if (!hit) return msg('ETF를 목록에서 선택하세요(코드 6자리 또는 이름).');
    if (!(amt > 0)) return msg('금액(원)을 입력하세요.');
    const ex = MY.find(x => x.code === hit); if (ex) ex.amt += amt; else MY.push({code: hit, amt});
    saveMy(); myPage();
    if (ex) $('#myMsg').textContent = `이미 담은 ETF라 금액을 합쳤습니다(${man(ex.amt)}).`;
    if (refocus) $('#myE').focus();
  };
  $('#myA').oninput = ev => fmtNum(ev.target);
  $('#myAdd').onclick = ev => add(ev.detail === 0);   // 마우스·터치로 눌렀을 땐 폰 키보드가 뜨지 않게
  $('#myA').onkeydown = ev => { if (ev.key === 'Enter') add(true); };
  $('#myEx').onclick = () => { const pick = list.filter(e => e.target === '포함').slice(0,3).map(e => e.code); MY = pick.map((c, i) => ({code: c, amt: [5000000, 3000000, 2000000][i]})); saveMy(); myPage(); };
  const c = $('#myClr'); if (c) c.onclick = () => { MY = []; saveMy(); myPage(); };
  document.querySelectorAll('[data-rm]').forEach(b => b.onclick = () => { const i = +b.dataset.rm; MY.splice(i, 1); saveMy(); myPage(); (document.querySelectorAll('[data-rm]')[i] || document.querySelector('[data-rm]'))?.focus({preventScroll: true}); });
}

/* ⑧ 선정 규칙 */
const rcpUrl = r => `https://dart.fss.or.kr/dsaf001/main.do?rcpNo=${r}`;
const rcpDate = r => `${r.slice(0, 4)}-${r.slice(4, 6)}-${r.slice(6, 8)}`;
const na = '<span class="na">공시에서 확인되지 않음</span>';
const val = t => t ? esc(t).replace(/\n/g, '<br>') : na;
function modePill(code) {
  const m = SEL[code] && SEL[code].mode; if (!m || !m.kind) return '';
  return `<span class="pill" style="font-size:11px;padding:0 7px">${m.kind}${m.covered_call ? '·커버드콜' : ''}</span>`;
}
// 저장된 비고·후속 확인에는 작업 메모가 섞여 있어, 이용자에게 필요한 문구만 골라 보여준다
function publicNote(s) {
  const out = [], f = /^유지 확인.*?(\d{4}-\d{2}-\d{2})/.exec(s.follow || '');
  if (f) out.push(`기초지수 이름 확인: ${f[1]} 기준`);
  (s.note || '').split(' / ').filter(x => /(변경 반영|원문에서 보충)/.test(x)).forEach(x => out.push(x));
  return out.join(' · ');
}
function renderRules(e, gs) {
  const s = SEL[e.code];
  if (!s) { $('#rules').innerHTML = '<h2>선정 규칙<small>종목을 뽑고 비중을 정하는 방식</small></h2><div class="empty">규칙 데이터가 없습니다.</div>'; return; }
  const m = s.mode || {}, top = e.hd[0];
  const lvl = s.level || '';
  const lvBadge = /DART 원본/.test(lvl) && !/없음/.test(lvl) ? '<span class="bd ok">DART 원본 기반</span>' : /자동/.test(lvl) ? '<span class="bd warn">자동 추출</span>' : '<span class="bd mid">운용사 문서 기반</span>';
  const items = [];
  if (m.kind === '액티브') {   // 저장된 상한·종목 수는 비교지수의 규칙이라 액티브 ETF 와는 대조하지 않는다
    items.push(`<span class="ck mid">–</span><b>비중 상한</b> ${s.cap ? '비교지수 규칙(참고) ' + esc(s.cap) : '규칙 미확인'} · 실제 최대 <b>${f1(top ? top[2] : 0)}%</b> (${esc(top ? top[1] : '-')})`);
    items.push(`<span class="ck mid">–</span><b>종목 수</b> ${s.n ? '비교지수 규칙(참고) ' + esc(s.n) : '규칙 미확인'} · 실제 <b>${e.n_hold}종목</b> <span class="note">(액티브 ETF는 운용 재량이 있어 일치 여부를 판단하지 않음)</span>`);
  } else {
  const ref = s.ref || {};
  if (ref.cap) {
    items.push(`<span class="ck mid">–</span><b>비중 상한 (참고)</b> 저장된 규칙 ${esc(s.cap)} · 실제 최대 <b>${f1(top ? top[2] : 0)}%</b> (${esc(top ? top[1] : '-')})<div class="note" style="margin:2px 0 0">${esc(ref.cap)}</div>`);
  } else if (s.cap_pct != null && !s.cap_complex) {
    const near = e.hd.filter(h => h[2] >= s.cap_pct - 0.5).length, over = top && top[2] > s.cap_pct + 0.5;
    items.push(`<span class="ck ${over ? 'wa' : 'ok'}">${over ? '△' : '✓'}</span><b>비중 상한</b> 규칙 ${f1(s.cap_pct)}% · 실제 최대 <b>${f1(top ? top[2] : 0)}%</b> (${esc(top ? top[1] : '-')})${near ? ` · 상한 근처(−0.5%p 이내) ${near}종목` : ''}
      <div class="note" style="margin:2px 0 0">${over ? '상한을 넘었습니다. 정기변경 사이 가격 변동이나 원문의 예외 규칙 때문일 수 있습니다. ' : ''}상한은 정기변경 시점 기준이라 이후 가격 변동으로 달라질 수 있습니다.</div>`);
  } else if (s.cap) {
    items.push(`<span class="ck mid">–</span><b>비중 상한</b> 원문에 예외 조항(특정·상위 종목 고정 비중 등)이 있어 단일 상한과 자동 대조하지 않았습니다. 실제 최대 <b>${f1(top ? top[2] : 0)}%</b> (${esc(top ? top[1] : '-')})`);
  } else {
    items.push(`<span class="ck mid">–</span><b>비중 상한</b> 규칙 미확인 · 실제 최대 <b>${f1(top ? top[2] : 0)}%</b> (${esc(top ? top[1] : '-')})`);
  }
  if (ref.n) {
    items.push(`<span class="ck mid">–</span><b>종목 수 (참고)</b> 저장된 규칙 ${esc(s.n)} · 실제 <b>${e.n_hold}종목</b><div class="note" style="margin:2px 0 0">${esc(ref.n)}</div>`);
  } else if (s.n_target != null) {
    const ok = s.n_exact ? e.n_hold === s.n_target : s.n_q === '최대' ? e.n_hold <= s.n_target : null;
    items.push(`<span class="ck ${ok === null ? 'mid' : ok ? 'ok' : 'wa'}">${ok === null ? '–' : ok ? '✓' : '△'}</span><b>종목 수</b> 규칙 ${esc(s.n)} · 실제 <b>${e.n_hold}종목</b>${ok === null ? ' <span class="note">(범위·약·상위 표기라 일치 여부는 판단하지 않음)</span>' : ok ? '' : '<div class="note" style="margin:2px 0 0">규칙의 종목 수는 지수 기준이나 편입 목표일 수 있어 실제 편입 수와 다를 수 있습니다(특히 액티브).</div>'}`);
  } else items.push(`<span class="ck mid">–</span><b>종목 수</b> 규칙 ${s.n ? esc(s.n) : '미확인'} · 실제 <b>${e.n_hold}종목</b>`);
  }
  const sc = SCR[e.code];
  if (sc) {
    const by = Object.fromEntries(sc.stocks.filter(x => !x.missing).map(x => [x.code, x]));
    const held = e.hd.map(h => by[h[0]]).filter(Boolean), none = e.hd.filter(h => !by[h[0]]).map(h => h[1]), N = held.length;
    const jo = v => v >= 10000 ? +(v / 10000).toFixed(2) + '조' : v.toLocaleString() + '억';
    const d8 = x => `${x.slice(0, 4)}-${x.slice(4, 6)}-${x.slice(6)}`;
    const [vMin, kind, n] = sc.val, per = kind === 'm' ? `${n}개월` : `${n}영업일`;
    const names = (l, k) => l.length ? ' (미달 ' + l.slice(0, 4).map(x => esc(x.name) + (k ? ' ' + jo(x[k]) : '')).join(', ') + (l.length > 4 ? ' 외 ' + (l.length - 4) : '') + ')' : '';
    const miss = none.length ? `<div class="note" style="margin:2px 0 0">시세를 확인하지 못한 종목: ${none.map(esc).join(', ')}</div>` : '';
    const basis = `<div class="note" style="margin:2px 0 0">KRX 시세, 기준일 ${d8(sc.base)}(정기변경 일정에서 추정)까지. 현재 담긴 종목만 확인했고, 기존 종목 완화 규칙은 반영하지 않았습니다.</div>`;
    if (sc.mcap) {
      const [mMin, mode] = sc.mcap;
      const lowP = held.filter(x => x.mcap < mMin), lowA = held.filter(x => x.avg_mcap < mMin);
      const ok = !none.length && !lowA.length && (mode === 'avg' || !lowP.length);
      const lines = mode === 'avg' ? `${per} 평균 시총: ${N - lowA.length}/${N}종목 충족${names(lowA, 'avg_mcap')}`
        : `기준일 시총: ${N - lowP.length}/${N}종목 충족${names(lowP, 'mcap')}<br>${per} 평균 시총: ${N - lowA.length}/${N}종목 충족${names(lowA, 'avg_mcap')}${lowP.length || lowA.length ? '<br>공시 문구에 시총 산정 방식이 없어 판정하지 않습니다.' : ''}`;
      items.push(`<span class="ck ${ok ? 'ok' : 'wa'}">${ok ? '✓' : '△'}</span><b>시총 요건</b> 규칙 ${jo(mMin)}원 이상 · ${ok ? `${N}종목 모두 충족` : '<b>확인 필요</b>'}<div class="note" style="margin:2px 0 0">${lines}</div>${miss}`);
    }
    const lowV = held.filter(x => x.avg_val < vMin), vOk = !none.length && !lowV.length;
    items.push(`<span class="ck ${vOk ? 'ok' : 'wa'}">${vOk ? '✓' : '△'}</span><b>거래대금 요건</b> 규칙 ${per} 일평균 ${vMin}억원 이상 · ${N - lowV.length}/${N}종목 충족${names(lowV)}${basis}${miss}`);
  }
  gs.filter(g => !noData(g)).forEach(g => {
    const low = [];
    e.hd.forEach(h => { if (h[4] !== 0) return; const d = h[5].filter(t => includedThemes([g]).includes(t[0])).reduce((q, t) => q + t[1] + ALPHA * t[2], 0); const sh = d / h[2]; if (sh < 0.5) low.push([h[1], h[2], sh]); });
    const unk = e.hd.filter(h => h[4] !== 0).length, lw = low.reduce((q, x) => q + x[1], 0);
    items.push(`<span class="ck mid">–</span><b>참고: ${esc(g.group)} 매출 비중 50% 미만 종목</b> ${low.length}개 (편입 비중 합 ${f1(lw)}%)
      <div class="note" style="margin:2px 0 0">50%는 이 서비스가 정한 참고 기준이며 ETF의 선정 규칙이 아닙니다. 규칙 위반 여부와는 관계없습니다.</div>${low.length ? `<div class="note" style="margin:2px 0 0">해당 종목: ${low.sort((a, b) => b[1] - a[1]).slice(0, 3).map(x => `${esc(x[0])} ${f0(x[2] * 100)}%`).join(', ')}${low.length > 3 ? ' 외 ' + (low.length - 3) : ''}</div>` : ''}${unk ? `<div class="note" style="margin:2px 0 0">매출 데이터 없는 ${unk}종목은 제외하고 계산했습니다.</div>` : ''}`);
  });
  const mv = (H.etfs[e.code] || {})[gs[0] ? gs[0].group : ''];
  if (mv && mv.moves.length) items.push(`<span class="ck mid">–</span><b>비중 변화</b> 규칙 ${s.rebal ? esc(s.rebal) : '미확인'}<div class="note" style="margin:2px 0 0">이력에서 관측된 변동: ${mv.moves.map(x => `${sd(x.from)}→${sd(x.to)} ${x.n_changed}종목`).join(', ')}</div>`);
  const kv = (k, v) => `<dt>${k}</dt><dd>${v}</dd>`;
  $('#rules').innerHTML = `<div class="hh"><h2>선정 규칙<small>종목을 뽑고 비중을 정하는 방식</small></h2><div>${m.kind ? `<span class="bd" style="color:var(--teal-d);border-color:var(--teal-d)">${esc(m.kind)}${m.covered_call ? ' · 커버드콜' : ''}</span>` : '<span class="bd mid">운용방식 미확인</span>'}${lvBadge}</div></div>
    <p class="lead desc">이 ETF가 어떤 규칙으로 종목을 뽑고 비중을 정하는지, 그리고 실제 구성이 규칙과 맞는지 대조합니다.</p>
    ${s.mchg ? `<div class="callout info"><b>지수 방법론 변경 공시(${rcpDate(s.mchg)})</b>가 있는 ETF입니다. 순도는 옛 구성이 아니라 <b>변경 후 최신 구성종목</b> 기준입니다. <a href="${rcpUrl(s.mchg)}" target="_blank" rel="noopener">공시 보기 ↗</a></div>` : ''}
    <div class="rl"><div><dl class="kv">
      ${kv('기초지수', `${val(s.idx && s.idx.replace(/\(구간 내[^)]*\)/, ''))}${s.org ? ` <span class="note">· ${esc(s.org)}</span>` : ''}`)}
      ${kv('편입 대상', val(s.universe))}${kv('종목 선정', val(s.pick))}
      ${s.active_pick ? kv('운용사 선정', esc(s.active_pick)) : ''}
      ${kv('비중 방식', val(s.weight))}${kv('비중 상한', val(s.cap))}${kv('종목 수', val(s.n))}${kv('정기변경', val(s.rebal))}
      ${kv('지수 기준일', s.base_date ? esc(s.base_date) + (s.base_val ? ` <span class="note">(기준지수 ${s.base_val})</span>` : '') : na)}
      ${kv('편입 사유 공개', s.reason_public === true ? '종목별 공개' : s.reason_public === false ? '종목별 사유는 공개되지 않음' : na)}
      ${s.tags.length ? kv('원문 표현', s.tags.map(t => `<span class="tagp">${esc(t)}</span>`).join('') + '<div class="note" style="margin:2px 0 0">원문에 해당 표현이 있다는 뜻이며, 실제 규칙은 원문을 확인하세요.</div>') : ''}
      </dl></div>
      <div class="cmp"><h3>규칙과 실제 구성 대조</h3>${items.map(x => `<div class="it">${x}</div>`).join('')}</div></div>
    <div class="src">${s.rcp ? `<a href="${rcpUrl(s.rcp)}" target="_blank" rel="noopener">${esc(s.doc || '근거 문서')} ↗</a>` : `<span class="note">${esc(s.doc || '근거 문서 접수번호 없음')}</span>`}
      ${s.rcp_latest ? `<a href="${rcpUrl(s.rcp_latest)}" target="_blank" rel="noopener">최신 후속 공시(${rcpDate(s.rcp_latest)}) ↗</a>` : ''}
      ${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">운용사 페이지 ↗</a>` : ''}</div>
    ${publicNote(s) ? `<p class="note">${esc(publicNote(s))}</p>` : ''}`;
}

/* ⑦ 순도 이력 */
const hMed = {};   // 그룹|엄격도 -> {날짜: 중앙값}
function histMedian(g) {
  const key = g + '|' + ALPHA;
  if (hMed[key]) return hMed[key];
  const by = {};
  const thin = rows.some(r => r.g.group === g && r.g.thin), blank = v => thin && v.series.every(s => !(s.direct + s.partial));
  Object.entries(H.etfs).forEach(([code, gs]) => { if (E[code]?.target !== '포함') return; const v = gs[g]; if (v && !blank(v)) v.series.forEach(s => (by[s.date] ??= []).push(spur(s))); });
  return hMed[key] = Object.fromEntries(Object.entries(by).map(([d, a]) => [d, median(a)]));
}
const sd = d => d.slice(5).replace('-', '/');
const dlt = v => { const x = z(v, 2); return `<span class="dl ${x > 0.005 ? 'up' : x < -0.005 ? 'dn' : ''}">${x > 0 ? '+' : ''}${x.toFixed(2)}%p</span>`; };
function chart(series, med) {
  const W = 560, Hh = 210, L = 46, R = 22, T = 18, B = 34, n = series.length;
  const up = series.map(s => (s.direct + s.partial) / (s.stock_pct || 1) * 100), di = series.map(spur), md = series.map(s => med[s.date]);
  const all = [...up, ...di, ...md]; let lo = Math.min(...all), hi = Math.max(...all); const step = hi - lo > 30 ? 20 : 10; lo = Math.max(0, Math.floor((lo - 2) / step) * step); hi = Math.min(100, Math.ceil((hi + 2) / step) * step);
  const X = i => n === 1 ? (L + W - R) / 2 : L + 34 + i * (W - L - R - 68) / (n - 1), Y = v => T + (hi - v) / (hi - lo || 1) * (Hh - T - B);
  const path = a => a.map((v, i) => (i ? 'L' : 'M') + X(i).toFixed(1) + ' ' + Y(v).toFixed(1)).join(' ');
  const ticks = []; for (let t = lo; t <= hi + .01; t += step) ticks.push(t);
  const lab = new Set(n <= 8 ? di.map((_, i) => i) : [0, n - 1, di.indexOf(Math.max(...di)), di.indexOf(Math.min(...di))]), every = Math.ceil(n / 8);
  return `<svg class="ch" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="순도 추이: ${series.map((s, i) => sd(s.date) + ' ' + di[i].toFixed(1) + '%').join(', ')}">
    ${ticks.map(t => `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--line)"/><text x="${L - 6}" y="${Y(t) + 4}" text-anchor="end">${t.toFixed(0)}%</text>`).join('')}
    <path d="${path(md)}" fill="none" stroke="var(--other)" stroke-width="2" stroke-dasharray="5 4"/>
    <path d="${path(up)}" fill="none" stroke="var(--partial)" stroke-width="2" stroke-dasharray="2 3"/>
    <path d="${path(di)}" fill="none" stroke="var(--direct)" stroke-width="2.5"/>
    ${di.map((v, i) => `<circle cx="${X(i)}" cy="${Y(v)}" r="4.5" fill="${lab.has(i) ? 'var(--direct)' : 'transparent'}" stroke="${lab.has(i) ? 'var(--surface)' : 'none'}" stroke-width="2"><title>${sd(series[i].date)} 순도(${pl()}) ${v.toFixed(2)}% · 상한 ${up[i].toFixed(2)}% · 테마 중앙값 ${md[i].toFixed(2)}% · ${series[i].n}종목</title></circle>
      ${lab.has(i) ? `<text class="v" paint-order="stroke" stroke="var(--surface)" stroke-width="5" stroke-linejoin="round" x="${X(i)}" y="${Y(v) - 10}" text-anchor="middle">${v.toFixed(1)}%</text>` : ''}${(n - 1 - i) % every === 0 ? `<text x="${X(i)}" y="${Hh - 10}" text-anchor="middle">${sd(series[i].date)}</text>` : ''}`).join('')}</svg>`;
}
function renderHistory(e, gs) {
  const hg = H.etfs[e.code] || {}, names = gs.map(g => g.group).filter(g => hg[g]);
  if (!names.length) { $('#history').innerHTML = '<h2>순도 이력<small>날짜별 순도 변화</small></h2><div class="empty">이력 데이터가 없습니다.</div>'; return; }
  const none = new Set(gs.filter(noData).map(g => g.group));
  // 다른 화면에서 따라온 '데이터 부족' 탭은 버리고, 이 화면에서 직접 누른 경우만 유지
  if (!names.includes(state.hg) || (none.has(state.hg) && state.hgPick !== e.code)) state.hg = names.find(n => !none.has(n)) || names[0];
  const tabs = names.length > 1 ? `<div class="tabs">${names.map(n => `<button aria-pressed="${n === state.hg}" data-g="${esc(n)}">${esc(n)}</button>`).join('')}</div>` : '';
  if (none.has(state.hg)) {
    $('#history').innerHTML = `<div class="hh"><h2>순도 이력<small>날짜별 순도 변화</small></h2>${tabs}</div><p class="lead" style="margin-bottom:0">${esc(state.hg)}로 분류된 매출이 거의 없어 순도 이력을 보여드리지 않습니다.</p>`;
    document.querySelectorAll('#history .tabs button').forEach(b => b.onclick = () => { state.hg = b.dataset.g; state.hgPick = e.code; state.hm = null; state.hmore = false; renderHistory(e, gs); $(`#history .tabs button[data-g="${b.dataset.g}"]`)?.focus({preventScroll: true}); });
    return;
  }
  const g = state.hg, v = hg[g], med = histMedian(g), total = v.series.length;
  const ser = state.hp ? v.series.slice(-state.hp) : v.series, moves = v.moves.slice(v.moves.length - (ser.length - 1));
  const s0 = ser[0], s1 = ser[ser.length - 1];
  const big = moves.filter(m => Math.abs(mvDelta(v, m)) >= 0.5).reverse();
  const sel = moves.find(m => m.to === state.hm) || big[0] || moves[moves.length - 1];
  const shown = state.hmore ? big : big.slice(0, 5);
  const periods = [['1주', 5, 0], ['1개월', 21, 5], ['3개월', 63, 21], ['전체', 0, 0]];   // [이름, 거래일 수, 이 일수보다 쌓여야 켜짐]
  $('#history').innerHTML = `<div class="hh"><h2>순도 이력<small>날짜별 순도 변화</small></h2>${names.length > 1 ? `<div class="tabs">${names.map(n => `<button aria-pressed="${n === g}" data-g="${esc(n)}">${esc(n)}</button>`).join('')}</div>` : ''}</div>
    <div class="tabs per" role="group" aria-label="기간">${periods.map(([nm, k, need]) => `<button aria-pressed="${k === state.hp}" data-p="${k}"${need && total <= need ? ' disabled title="데이터가 더 쌓이면 고를 수 있습니다"' : ''}>${nm}</button>`).join('')}</div>
    <p class="lead">${esc(g)} 순도(${pl()})가 ${sd(s0.date)}에 ${f1(spur(s0))}%였고 ${sd(s1.date)}에 ${f1(spur(s1))}%입니다 (${dlt(spur(s1) - spur(s0))}).</p>
    <div class="legend"><span><i style="background:var(--direct)"></i>순도(${pl()})</span><span><i style="background:var(--other)"></i>${esc(g)} ETF 중앙값</span></div>
    ${chart(ser, med)}
    ${big.length ? `<table class="fx days"><colgroup><col><col style="width:90px"><col style="width:100px"></colgroup><thead><tr><th>0.5%p 이상 바뀐 날 (${big.length})</th><th class="n">순도</th><th class="n">전날 대비</th></tr></thead><tbody>${shown.map(m => `<tr data-m="${m.to}" data-key tabindex="0" aria-selected="${m === sel}"${m === sel ? ' class="pick"' : ''}><td>${sd(m.from)} → ${sd(m.to)}</td><td class="n">${f1(spur(v.series.find(s => s.date === m.to)))}%</td><td class="n">${dlt(mvDelta(v, m))}</td></tr>`).join('')}</tbody></table>
      ${big.length > 5 ? `<button class="more">${state.hmore ? '접기' : `${big.length - 5}일 더 보기`}</button>` : ''}
      <p class="note">날짜를 누르면 아래에 그날 비중이 바뀐 종목이 나옵니다.</p>` : `<p class="note">이 기간에는 0.5%p 이상 바뀐 날이 없습니다. 아래는 가장 최근 변화입니다.</p>`}
    ${[sel].filter(Boolean).map(m => `<div class="mv"><div><h4>${sd(m.from)} → ${sd(m.to)}</h4>${dlt(mvDelta(v, m))}</div><div>
      <div class="t">${m.n_changed ? `비중이 바뀐 종목 ${m.n_changed}개` : '변화 없음'}${m.added.length ? ` · <b>편입</b> ${m.added.slice(0, 5).map(esc).join(', ')}${m.added.length > 5 ? ' 외 ' + (m.added.length - 5) : ''}` : ''}${m.removed.length ? ` · <b>편출</b> ${m.removed.slice(0, 5).map(esc).join(', ')}${m.removed.length > 5 ? ' 외 ' + (m.removed.length - 5) : ''}` : ''}</div>
      ${m.top.length ? `<table class="fx"><colgroup><col><col style="width:90px"><col style="width:90px"><col style="width:120px"></colgroup><thead><tr><th>주요 변동 종목</th><th class="n">비중 전</th><th class="n">비중 후</th><th class="n">직접 기여 변화</th></tr></thead><tbody>${m.top.map(t => `<tr><td>${esc(t[1])}</td><td class="n">${f2(t[2])}%</td><td class="n">${f2(t[3])}%</td><td class="n">${dlt(t[4])}</td></tr>`).join('')}</tbody></table>` : ''}</div></div>`).join('')}
    <p class="note">기업별 테마 매출 비중은 ${REPORT} 기준으로 고정이므로, 순도 변화는 편입 비중 변화(편입·편출 포함)만 반영합니다. 표의 직접 기여 변화는 해당 종목의 표방 테마 직접 매출 기여(%p) 변화이며, 부분 연관 반영분은 포함하지 않습니다.${total < 20 ? ` 관측 ${total}일로 추세를 말하기엔 이릅니다.` : ''}</p>`;
  const redraw = focus => { renderHistory(e, gs); if (focus) $('#history ' + focus)?.focus({preventScroll: true}); };
  document.querySelectorAll('#history .tabs:not(.per) button').forEach(b => b.onclick = () => { state.hg = b.dataset.g; state.hgPick = e.code; state.hm = null; state.hmore = false; redraw(`.tabs button[data-g="${b.dataset.g}"]`); });
  document.querySelectorAll('#history .per button').forEach(b => b.onclick = () => { state.hp = +b.dataset.p; state.hm = null; state.hmore = false; redraw(`.per button[data-p="${b.dataset.p}"]`); });
  document.querySelectorAll('#history tr[data-m]').forEach(r => r.onclick = () => { state.hm = r.dataset.m; redraw(`tr[data-m="${r.dataset.m}"]`); });
  const more = $('#history .more'); if (more) more.onclick = () => { state.hmore = !state.hmore; redraw('.more'); };
}

/* 데이터 신뢰도 */
function renderTrust(e, cov) {
  const bad = e.hd.filter(h => h[4] !== 0 || h[3] / h[2] > .3).sort((a, b) => b[3] - a[3]);
  $('#trust').innerHTML = `<h2>데이터 신뢰도<small>이 화면의 수치를 어디까지 믿을 수 있는지</small></h2><p class="lead">순도는 ${REPORT} 기준 부문 매출과 ${D.base_date} 편입 비중으로 계산합니다. 이 ETF에서 부문 매출 데이터가 있는 종목의 비중은 <b>${f1(cov)}%</b>입니다.</p>
    ${bad.length ? `<table class="fx"><colgroup><col style="width:30%"><col style="width:80px"><col style="width:100px"><col></colgroup><thead><tr><th>확인이 필요한 종목</th><th class="n">편입 %</th><th class="n">미확인 %p</th><th>사유</th></tr></thead><tbody>
    ${bad.map(h => `<tr><td>${EV.cos[h[0]] ? `<a class="l" href="#" data-ev="${h[0]}" data-etf="${e.code}">${esc(h[1])}</a>` : esc(h[1])}</td><td class="n">${f2(h[2])}</td><td class="n">${f2(h[3])}</td><td>${h[4] === 1 ? '부문 매출 데이터 없음' : h[4] === 2 ? '일부 부문 테마 미분류' : '매출 일부가 부문에 잡히지 않음'}</td></tr>`).join('')}</tbody></table>` : '<div class="callout info">미확인 비중이 큰 종목이 없습니다.</div>'}`;
}

/* ---------- 테마 바구니 ---------- */
const BK_MIN = 0.10, BK_TOP = 10, BK_MINN = 5, BK_CAPW = 0.20, BK_CAP = 1500e8, BK_VAL = 5e8;   // 최소 순도 · 담을 종목 수 · 최소 종목 수 · 한 종목 상한 · 시가총액 · 거래대금
const BK_MODES = [['purity', '순도 중심', '순도 80% · 시가총액 20% 비례'], ['cap', '시가총액 비례', '시가총액에 비례'], ['eq', '동일 비중', '모든 종목에 같은 금액']];
let BKS = (() => {
  const def = {theme: BSK.themes.includes('로봇') ? '로봇' : BSK.themes[0], budget: 10000000, mode: 'purity'};
  try { const o = JSON.parse(localStorage.getItem('basketState')); if (o) return {theme: BSK.themes.includes(displayTheme(o.theme)) ? displayTheme(o.theme) : def.theme, budget: o.budget >= 100000 ? o.budget : def.budget, mode: BK_MODES.some(m => m[0] === o.mode) ? o.mode : def.mode}; } catch (e) {}
  return def;
})();
const BKE = {key: '', sh: {}, rm: new Set(), add: [], open: new Set()};   // 이용자가 직접 고친 값(조건이 바뀌면 처음 계산값으로)
const bkSave = () => { try { localStorage.setItem('basketState', JSON.stringify(BKS)); } catch (e) {} };
const bkPur = (c, t) => { const s = BSK.co[c].s[t]; return s ? s[0] + ALPHA * s[1] : 0; };
const bkAlpha = () => ALPHA === 0 ? '직접 매출만' : ALPHA === 1 ? '직접 매출' : `직접 + 부분 ${Math.round(ALPHA * 100)}% 반영`;
const bkWon = v => Math.round(v).toLocaleString('ko-KR');
const bkEok = v => v >= 1e12 ? (v / 1e12).toFixed(1) + '조' : Math.round(v / 1e8).toLocaleString('ko-KR') + '억';
const bkPc = v => v == null ? '<b>-</b>' : `<b class="${v > 0 ? 'up' : v < 0 ? 'dn' : ''}">${v > 0 ? '+' : ''}${(v * 100).toFixed(1)}%</b>`;
function bkWeights(pick, mode) {
  const n = pick.length, w = {};
  if (!n) return w;
  const sd = pick.reduce((s, x) => s + x.d, 0), sc = pick.reduce((s, x) => s + x.o.c, 0);
  pick.forEach(x => { w[x.c] = mode === 'cap' ? x.o.c / sc : mode === 'eq' ? 1 / n : .8 * x.d / sd + .2 * x.o.c / sc; });
  if (n < BK_MINN) return w;                      // 종목이 5개 미만이면 한 종목 상한을 지킬 수 없어 적용하지 않는다
  for (let i = 0; i < 30; i++) {
    const over = pick.filter(x => w[x.c] > BK_CAPW + 1e-12); if (!over.length) break;
    const ex = over.reduce((s, x) => s + w[x.c] - BK_CAPW, 0), under = pick.filter(x => w[x.c] <= BK_CAPW + 1e-12), base = under.reduce((s, x) => s + w[x.c], 0);
    over.forEach(x => { w[x.c] = BK_CAPW; }); under.forEach(x => { w[x.c] += ex * w[x.c] / base; });
  }
  return w;
}
function bkCalc() {
  const t = BKS.theme, B = BKS.budget;
  const key = [t, B, BKS.mode, ALPHA].join('|');
  if (BKE.key !== key) Object.assign(BKE, {key, sh: {}, rm: new Set(), add: [], open: new Set()});
  const all = Object.entries(BSK.co).map(([c, o]) => ({c, o, d: bkPur(c, t)})).filter(x => x.d > 0);
  const low = [], ex = [], ok = [];
  all.forEach(x => {
    if (x.d < BK_MIN) { low.push(x); return; }
    const why = []; if (x.o.c < BK_CAP) why.push('시가총액 1,500억 미만'); if (x.o.v < BK_VAL) why.push('거래대금 5억 미만');
    why.length ? ex.push(Object.assign(x, {why: why.join(' · ')})) : ok.push(x);
  });
  const cmp = (a, b) => b.d - a.d || b.o.c - a.o.c;
  ok.sort(cmp); ex.sort(cmp); low.sort(cmp);
  const pick = ok.slice(0, BK_TOP), w = bkWeights(pick, BKS.mode);
  const rows = pick.filter(x => !BKE.rm.has(x.c)).map(x => Object.assign({}, x, {w0: w[x.c], init: Math.floor(B * w[x.c] / x.o.p)}));
  const avgAmt = rows.length ? rows.reduce((s, x) => s + x.init * x.o.p, 0) / rows.length : B / BK_MINN;
  BKE.add.forEach(c => { const o = BSK.co[c]; rows.push({c, o, d: bkPur(c, t), added: 1, init: Math.max(1, Math.floor(avgAmt / o.p))}); });
  rows.forEach(x => { x.sh = BKE.sh[x.c] ?? x.init; x.amt = x.sh * x.o.p; });
  const used = rows.reduce((s, x) => s + x.amt, 0);
  rows.forEach(x => { x.w = used ? x.amt / used : 0; });
  return {t, B, ok, ex, low, pick, rows, rest: ok.slice(BK_TOP), used, left: B - used, capon: pick.length >= BK_MINN,
    avg: used ? rows.reduce((s, x) => s + x.d * x.amt, 0) / used : 0, removed: pick.filter(x => BKE.rm.has(x.c))};
}
function bkDetail(x, t) {
  const o = x.o, f = o.f || {};
  const fin = o.fin ? '<div class="g wide"><h4>재무 지표</h4><div class="k"><b class="na2">금융회사</b><small>일반 기업과 같은 방식으로 영업이익률·부채비율을 계산하지 않습니다</small></div></div>'
    : !o.f ? '<div class="g wide"><h4>재무 지표</h4><div class="k"><b class="na2">재무 데이터 없음</b></div></div>'
    : (f.om != null ? `<div class="g"><h4>수익성</h4><div class="k"><small>영업이익률</small><b>${(f.om * 100).toFixed(1)}%</b></div>${f.op != null ? `<div class="k"><small>영업손익</small><b>${Math.round(f.op / 1e8).toLocaleString('ko-KR')}억</b></div>` : ''}</div>` : '')
    + (f.dr != null ? `<div class="g"><h4>안정성</h4><div class="k"><small>부채비율</small><b>${Math.round(f.dr * 100)}%</b></div></div>` : '')
    + (f.pbr != null ? `<div class="g"><h4>밸류에이션</h4><div class="k"><small>PBR</small><b>${f.pbr.toFixed(1)}배</b></div></div>` : '');
  const s = o.s[t] || [0, 0];
  const theme = `<div class="k"><small>${esc(t)} 직접 매출</small><b>${f0(s[0] * 100)}%</b></div>${s[1] > 0 ? `<div class="k"><small>부분 연관</small><b>${f0(s[1] * 100)}%</b></div>` : ''}`;
  return `<tr class="bk-x"><td></td><td colspan="9"><div class="bk-dt"><div class="gs">${fin}
    <div class="g"><h4>시세·비중</h4><div class="k"><small>내 바구니 비중</small><b>${f1(x.w * 100)}%</b></div><div class="k"><small>현재가</small><b>${bkWon(o.p)}원</b></div><div class="k"><small>시가총액</small><b>${bkEok(o.c)}</b></div></div>
    <div class="g mom"><h4>최근 주가 흐름</h4><div class="k"><small>1개월</small>${bkPc(o.r1)}</div><div class="k"><small>3개월</small>${bkPc(o.r3)}</div><div class="k"><small>올해</small>${bkPc(o.ry)}</div></div>
    <div class="g"><h4>테마 매출</h4>${theme}</div></div>
    <div class="ft"><span>${o.f ? `${BSK.fin_period.slice(0, 4)}년 3분기 보고서 기준(3개월 단독) · 자본 = 자산 − 부채` : ''}</span>${CO[x.c] ? `<a class="l" href="#/co/${x.c}">회사 상세 화면으로 이동 →</a>` : ''}</div></div></td></tr>`;
}
function basketPage() {
  const C = bkCalc(), t = C.t, n = C.rows.length;
  const mode = BK_MODES.find(m => m[0] === BKS.mode);
  const zero = C.rows.filter(x => x.sh === 0), edited = Object.keys(BKE.sh).length || BKE.rm.size || BKE.add.length;
  const addable = Object.entries(BSK.co).map(([c, o]) => ({c, o, d: bkPur(c, t)})).filter(x => x.d > 0 && !C.rows.some(r => r.c === x.c)).sort((a, b) => b.d - a.d || b.o.c - a.o.c);
  const body = C.rows.map((x, i) => {
    const changed = !x.added && x.sh !== x.init, over = C.capon && edited && x.w > BK_CAPW + 1e-9;   // 1주 단위 맞춤으로 생기는 차이는 표시하지 않고, 직접 고친 뒤 20%를 넘을 때만 표시
    const tags = (x.added ? '<em class="bt add">직접 추가</em>' : '') + (changed ? `<em class="bt chg">${x.init}주→${x.sh}주</em>` : '') + (over ? '<em class="bt bad">20% 초과</em>' : '');
    const row = `<tr class="bk-r${x.added || changed ? ' ed' : ''}" data-bk="open" data-c="${x.c}"><td class="n">${i + 1}</td>
      <td><b><span class="chev">${BKE.open.has(x.c) ? '▾' : '▸'}</span>${esc(x.o.n)}</b><small class="sub"><span class="mono">${x.c}</span>${tags}</small></td>
      <td class="n"><span class="bk-bar"><i style="width:${Math.min(100, x.d * 100)}%"></i></span><b>${f0(x.d * 100)}%</b></td>
      <td class="n">${bkEok(x.o.c)}</td><td class="n">${x.o.r3 == null ? '<span class="na">-<small>3개월 전 가격 없음</small></span>' : bkPc(x.o.r3)}</td>
      <td class="n"><b>${f1(x.w * 100)}%</b>${!x.added && x.w0 != null ? `<small>목표 ${f1(x.w0 * 100)}%</small>` : ''}</td>
      <td class="n">${bkWon(x.o.p)}<span class="wn">원</span></td>
      <td class="n"><span class="bk-st"><button data-bk="dec" data-c="${x.c}" aria-label="한 주 줄이기">−</button><b>${x.sh}</b><button data-bk="inc" data-c="${x.c}" aria-label="한 주 늘리기">+</button></span></td>
      <td class="n">${bkWon(x.amt)}<span class="wn">원</span></td><td class="n"><button class="xb" data-bk="rm" data-c="${x.c}" aria-label="종목 빼기">✕</button></td></tr>`;
    return row + (BKE.open.has(x.c) ? bkDetail(x, t) : '');
  }).join('');
  const banner = !n ? `<div class="bk-bad">순도 ${f0(BK_MIN * 100)}% 이상이면서 시가총액·거래대금 기준을 통과한 종목이 없어 담을 수 없습니다.</div>`
    : C.pick.length < BK_MINN ? `<div class="bk-bad"><b>후보가 부족해 ${C.pick.length}종목만 담았습니다.</b> 순도 ${f0(BK_MIN * 100)}% 이상이면서 시가총액·거래대금 기준을 통과한 종목이 ${C.pick.length}개뿐이라 최소 ${BK_MINN}종목에 못 미칩니다. 종목이 ${BK_MINN}개 미만이면 한 종목 최대 ${f0(BK_CAPW * 100)}% 상한은 적용하지 않습니다.</div>` : '';
  const zeroMsg = zero.length ? `<div class="bk-warn">예산이 부족해 1주도 살 수 없는 종목이 있습니다: ${zero.map(x => esc(x.o.n)).join(', ')}. 예산을 늘리거나 해당 종목을 빼 보세요.</div>` : '';
  const li = (x, extra) => `<li><b>${esc(x.o.n)}</b> <span class="mono">${x.c}</span> · ${esc(t)} 순도 ${x.d < .01 ? '1% 미만' : f0(x.d * 100) + '%'}${extra ? ' — ' + extra : ''}</li>`;
  $('#app').innerHTML = `<div class="crumb"><a href="#/">ETF 탐색기</a> / 테마 바구니</div><h1>나만의 테마 바구니</h1>
  <p class="lead">테마와 예산을 넣으면, 그 테마 매출 비중(순도)이 높은 회사를 같은 규칙으로 담아 계산해 보여 줍니다. 입력값은 이 브라우저에만 저장됩니다.</p>
  <div class="hs card"><div class="sh"><b>바구니 설정</b><span class="sd">테마 · 예산 · 배분 방식을 고르면 같은 규칙으로 종목을 담아 계산합니다</span></div><div class="bk-form">
    <div><label for="bkT">테마</label><select id="bkT">${BSK.themes.map(k => `<option${k === t ? ' selected' : ''}>${esc(k)}</option>`).join('')}</select></div>
    <div><label for="bkB">예산(원)</label><input id="bkB" type="text" inputmode="numeric" autocomplete="off" value="${bkWon(BKS.budget)}" style="width:150px"></div>
    <div><label>배분 방식</label><div class="tabs" role="group" aria-label="배분 방식">${BK_MODES.map(m => `<button aria-pressed="${m[0] === BKS.mode}" data-bk="mode" data-m="${m[0]}">${m[1]}</button>`).join('')}</div></div></div>
    <div class="bk-warn bk-disc" style="margin-top:12px">투자 권유나 추천이 아닙니다. 선택한 테마·예산·배분 방식에 같은 규칙을 적용한 계산 결과이며, 같은 조건이면 누구에게나 같은 결과가 나옵니다. 매매 결정과 책임은 이용자에게 있습니다.</div></div>
  <div class="hs"><div class="sh"><b>결과 요약</b><span class="sd">이 설정으로 담았을 때의 한눈에 보기</span></div><div class="kpis bkk"><div class="kpi"><b>${n}종목</b><span>순도 ${f0(BK_MIN * 100)}% 이상 중 상위 ${BK_TOP}개까지</span></div>
    <div class="kpi"><b>${bkWon(C.used)}원</b><span>예산의 ${f1(C.used / C.B * 100)}%</span></div>
    <div class="kpi"><b${C.left < 0 ? ' class="dn"' : ''}>${C.left < 0 ? '예산 초과 ' : ''}${bkWon(Math.abs(C.left))}원</b><span>${C.left < 0 ? '주 수를 늘려 예산을 넘었습니다' : '1주 단위로 맞추고 남은 돈'}</span></div>
    <div class="kpi"><b>${n ? f0(C.avg * 100) + '%' : '-'}</b><span>평균 순도(금액 비중으로 가중)</span></div></div></div>
  <div class="hs card bkc"><div class="rkhead"><b>${esc(t)} 바구니 — 종목 ${n}개</b><span>줄을 누르면 지표가 펼쳐집니다 · 주 수는 −/+, 빼기는 ✕ · 순위는 순도 기준</span></div><div class="bkin">
    ${n ? `<table class="bk"><thead><tr><th class="n">순위</th><th>종목</th><th class="n">순도</th><th class="n">시가총액</th><th class="n">3개월 수익률</th><th class="n">내 바구니 비중</th><th class="n">현재가<span class="wu">(원)</span></th><th class="n">주 수</th><th class="n">금액<span class="wu">(원)</span></th><th></th></tr></thead><tbody>${body}</tbody></table>` : ''}
    ${banner}${zeroMsg}
    <div class="bk-add"><select id="bkAdd" aria-label="종목 추가"><option value="">＋ 종목 추가 (이 테마 종목에서 고르기)</option>${addable.map(x => `<option value="${x.c}">${esc(x.o.n)} ${x.c} · 순도 ${f0(x.d * 100)}%${x.o.c < BK_CAP || x.o.v < BK_VAL ? ' · 유동성 기준 미달' : ''}</option>`).join('')}</select>
      <button class="btn" data-bk="reset">처음 계산값으로 되돌리기</button></div>
    ${C.removed.length ? `<div class="bk-rm">내가 뺀 종목: ${C.removed.map(x => `<button class="btn" data-bk="back" data-c="${x.c}">${esc(x.o.n)} ✕ → 다시 넣기</button>`).join(' ')}</div>` : ''}
    <p class="note">배분 방식: ${mode[2]}${C.capon ? '. 한 종목 최대 20%' : ''}. 1주 단위로 맞추기 때문에 실제 비중은 목표 비중과 조금 다를 수 있습니다. 가격은 ${BSK.date} 종가 기준이며 실시간 가격이 아닙니다. 3개월 수익률은 ${BSK.d3} 무렵 종가 대비 ${BSK.date} 종가로, 과거 수치이며 앞으로의 수익을 뜻하지 않습니다. 직접 고친 값은 테마·예산·배분 방식·엄격도를 바꾸면 처음 계산값으로 돌아갑니다.</p></div></div>
  <div class="grid2b"><div class="hs card"><div class="sh"><b>유동성 때문에 뺀 종목 (${C.ex.length}개)</b><span class="sd">시가총액 1,500억 미만 또는 거래대금 5억 미만</span></div><ul class="bk-ul">${C.ex.slice(0, 8).map(x => li(x, x.why)).join('') || '<li class="na">없음</li>'}${C.ex.length > 8 ? `<li class="na">외 ${C.ex.length - 8}개</li>` : ''}</ul></div>
  <div class="hs card"><div class="sh"><b>${C.rest.length ? `순위 밖 종목 (${C.rest.length}개) · ` : ''}순도 ${f0(BK_MIN * 100)}% 미만 (${C.low.length}개)</b><span class="sd">담지 않은 후보</span></div>${C.rest.length ? `<p class="note">순도 상위 ${BK_TOP}개만 담습니다</p><ul class="bk-ul">${C.rest.slice(0, 5).map(x => li(x)).join('')}${C.rest.length > 5 ? `<li class="na">외 ${C.rest.length - 5}개</li>` : ''}</ul>` : ''}
    <p class="note">테마 매출이 있지만 비중이 낮은 회사는 후보에서 뺍니다.</p><ul class="bk-ul">${C.low.slice(0, 6).map(x => li(x)).join('') || '<li class="na">없음</li>'}${C.low.length > 6 ? `<li class="na">외 ${C.low.length - 6}개</li>` : ''}</ul></div></div>`;
  bindBasket();
}
function bindBasket() {
  const app = $('#app'), re = () => basketPage();
  $('#bkT').onchange = e => { BKS.theme = e.target.value; bkSave(); re(); };
  $('#bkB').oninput = e => fmtNum(e.target);
  $('#bkB').onchange = e => { const v = numOf(e.target.value); if (v >= 100000) { BKS.budget = v; bkSave(); } re(); };
  $('#bkB').onkeydown = e => { if (e.key === 'Enter') e.target.blur(); };
  $('#bkAdd').onchange = e => { if (e.target.value) { BKE.add.push(e.target.value); BKE.open.add(e.target.value); } re(); };
  app.onclick = ev => {
    const b = ev.target.closest('[data-bk]'); if (!b || !$('#bkT')) return;
    const act = b.dataset.bk, c = b.dataset.c, cur = () => (bkCalc().rows.find(x => x.c === c) || {sh: 0});
    if (act === 'mode') { BKS.mode = b.dataset.m; bkSave(); }
    else if (act === 'inc') BKE.sh[c] = cur().sh + 1;
    else if (act === 'dec') BKE.sh[c] = Math.max(0, cur().sh - 1);
    else if (act === 'rm') { if (BKE.add.includes(c)) BKE.add = BKE.add.filter(x => x !== c); else BKE.rm.add(c); delete BKE.sh[c]; BKE.open.delete(c); }
    else if (act === 'back') BKE.rm.delete(c);
    else if (act === 'reset') Object.assign(BKE, {sh: {}, rm: new Set(), add: [], open: new Set()});
    else if (act === 'open') { if (ev.target.closest('a,button,select,input')) return; BKE.open.has(c) ? BKE.open.delete(c) : BKE.open.add(c); }
    re();
    if (act === 'inc' || act === 'dec' || act === 'mode') { const nb = act === 'mode' ? document.querySelector(`[data-bk="mode"][data-m="${b.dataset.m}"]`) : document.querySelector(`[data-bk="${act}"][data-c="${c}"]`); if (nb) nb.focus({preventScroll: true}); }
  };
}

/* 방법론 */
function methodPage() {
  $('#app').innerHTML = `<div class="crumb"><a href="#/">ETF 탐색기</a> / 방법론</div><h1>방법론</h1>
  <p class="lead">순도를 어떻게 계산하는지, 어떤 데이터를 쓰고 어디에 한계가 있는지 설명합니다.</p>
  <div class="card hs dt"><h2>순도 계산식<small>ETF의 테마 순도를 구하는 방법</small></h2>
    <p>테마 순도 = Σ(편입 비중 × 해당 테마 매출 비중) ÷ 전체 주식 편입 비중 × 100</p>
    <p>‘+’로 표시된 테마는 해당 ETF에서 두 매출 비중을 합산합니다. 정보기술 종합 ETF 5종은 IT/소프트웨어와 IT/하드웨어를 합산하고 반도체·게임·AI는 제외합니다. 복합 ETF의 별도 순도는 각각 계산합니다. 공시 매출 비중 합계가 100%인 종목에서 V3 분류를 통과한 직접 연관 매출만 반영합니다. 기타와 미확인 매출은 분모에 남습니다.</p>
    <p>31개 매출 테마 중 은행·증권·보험·기타금융은 금융으로 묶습니다. 화면의 ETF 테마 그룹과 공시 근거의 원래 분류는 다를 수 있습니다.</p></div>
    <div class="card hs dt"><h2>데이터와 한계<small>기준일·분류 모델과 해석할 때 주의할 점</small></h2>
    <p>편입 기준일 ${esc(D.base_date)} · 매출 기준 ${esc(D.source_period)} · 분류 모델 ${esc(D.model)}</p>
    <p>순도 이력은 같은 매출 자료에 날짜별 편입 비중을 적용한 결과입니다. 분류 기업이 25곳 미만인 테마는 참고용입니다.</p>
    <p>금융사는 사업부 태그가 없으면 전사 단일 항목으로 처리합니다. AI 분류에는 오류가 있을 수 있습니다. 각 종목의 DART 원문을 확인하세요.</p></div>`;
}
route();
