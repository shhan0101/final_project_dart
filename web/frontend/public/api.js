async function get(path) {
  const response = await fetch('/api/' + path);
  if (!response.ok) throw new Error(path + ' ' + response.status);
  return response.json();
}

export async function loadEvidence(code, company) {
  try {
    const result = await get('companies/' + encodeURIComponent(code) + '/evidence');
    if (result.receipt !== company.rcp || result.quotes.length !== company.segs.length)
      throw new Error('Snapshot changed');
    company.segs.forEach((s, i) => s.e = result.quotes[i]);
    company.loaded = true;
    company.error = '';
  } catch {
    company.error = '근거를 불러오지 못했습니다. 화면을 새로 고쳐 주세요.';
  }
}

// The chart renderer uses percentage points for ETF weights and fractions for sales.
function position(h, company) {
  const w = h.weight ?? 0;
  if (!company) return [h.code,h.name,w,w,1,[],[],0];
  const shares = new Map(), items = [];
  let unknown = 0;
  for (const s of company.segs) {
    const pp = s.ratio * w;
    if (!s.group) {
      unknown += pp;
      continue;
    }
    if (!shares.has(s.group)) shares.set(s.group,[s.group,0,0,0]);
    shares.get(s.group)[s.l === 'direct' ? 1 : 2] += pp;
    items.push([s.n,pp,s.group,s.l]);
  }
  return [h.code,h.name,w,unknown,unknown > 0 ? 2 : 0,[...shares.values()],items,company.segs.length];
}

// Use the same display keys for rankings, history, and basket shares.
export const displayTheme = name => name?.replace(/^(건설|기계|운송)\(기타\)$/, '$1');
const displayKeys = map => Object.fromEntries(
  Object.entries(map).map(([theme,value]) => [displayTheme(theme),value])
);

export async function load() {
  const [data,H,BSK,SCR] = await Promise.all([
    ...['explorer','history','basket'].map(get),
    fetch('screen.json').then(r => r.ok ? r.json() : {}).catch(() => ({}))  // KRX 시총·거래대금 고정 자료
  ]);
  for (const code of Object.keys(H.etfs)) H.etfs[code] = displayKeys(H.etfs[code]);
  BSK.themes = BSK.themes.map(displayTheme);
  for (const stock of Object.values(BSK.co)) stock.s = displayKeys(stock.s);
  const cos = Object.create(null), SEL = Object.create(null);
  for (const c of Object.values(data.companies)) {
    cos[c.code] = {
      n:c.name, per:data.period, pb:'누적', src:'DART', currency:c.currency,
      rev:c.total, rcp:c.receipt, fin:c.segments[0]?.kind === 'finance_single',
      segs:c.segments.map(s => ({
        n:s.item, r:s.amount, ratio:s.ratio, c:s.cell, v:s.theme ? 'TABLE_CHECKED' : 'UNKNOWN',
        t:s.theme, group:displayTheme(data.aliases[s.theme] || s.theme), l:s.relation, w:s.reason
      }))
    };
  }
  const etfs = data.funds.map(({holdings,rules,...fund}) => {
    SEL[fund.code] = rules;
    fund.groups = fund.groups.map(g => ({
      ...g, group:displayTheme(g.group), members:g.members?.map(displayTheme)
    }));
    return {...fund, n_hold:holdings.length, hd:holdings.map(h => position(h,cos[h.code]))};
  });
  return {
    D:{base_date:data.day,source_period:data.period || '',model:data.model,etfs},
    EV:{period:data.period,model:data.model,cos}, H, SEL, BSK, SCR
  };
}
