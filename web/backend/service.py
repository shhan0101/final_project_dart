"""Join one published DART run with portfolio snapshots. All weights in percentage points."""
from collections import Counter, defaultdict
from decimal import Decimal
from math import isclose
import re

from .purity import GROUPS, estimate
from .schemas import Basket, Company, Evidence, Explorer, Fund, Group, History, Segment

ALIASES = {tag: group for group, tags in GROUPS.items()
           if group == "금융" or group.endswith("(기타)") for tag in tags}


# Broad information technology benchmarks only. Keep the source ETF tag intact.
IT_CODES = {"139260", "261060", "266370", "326240", "363580"}
IT_PAIR = ("IT/소프트웨어", "IT/하드웨어")


def theme_bases(code, tags):
    bases = {}
    for tag in (tags or "").split("|"):
        tag = tag.strip()
        if not tag:
            continue
        members = IT_PAIR if code in IT_CODES and tag in IT_PAIR else (tag,)
        bases[tag] = members
    return bases


def rules(fund):
    fields = 'org universe pick weight cap n rebal base_date base_val reason_public doc level active_pick'.split()
    result = {k: fund.get(k) for k in fields}
    mode = fund.get('mode') or ''
    kind = '액티브' if '액티브' in mode else '패시브' if '패시브' in mode else ''
    result.update(idx=fund['benchmark'],tags=[],mode=dict(kind=kind,covered_call='커버드콜' in mode))
    result['rcp'] = next(iter(re.findall(r'(?<!\d)\d{14}(?!\d)',fund.get('rcp') or '')),None)
    cap = re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*%\s*(?:이하)?\s*',fund.get('cap') or '')
    n = re.fullmatch(r'\s*(최대)?\s*(\d+)\s*(?:개|종목|개사)?\s*',fund.get('n') or '')
    if cap:
        result['cap_pct'] = float(cap[1])
    if n:
        result.update(n_target=int(n[2]),n_exact=not n[1],n_q=n[1])
    return result


def classify_items(sales):
    by_company, quotes, shares = defaultdict(list), defaultdict(list), {}
    for r in sales:
        key = r['code']
        evidence = r['evidence']
        quotes[key].append('\n'.join(map(str,evidence)) if isinstance(evidence,list) else str(evidence or ''))
        accepted = r['relation'] in ('direct','partial') and r['verdict']=='통과' and r['label']!='기타'
        r['theme'] = r['label'] if accepted else None
        by_company[key].append(r)
    companies, evidence = {}, {}
    for code, rows in by_company.items():
        if any(r['ratio'] is None or not 0 <= r['ratio'] <= 1 for r in rows):
            continue
        if len({r['receipt'] for r in rows})!=1 or not isclose(sum(float(r['ratio']) for r in rows),1,abs_tol=1e-5):
            continue
        first = rows[0]
        parts, dist = [], defaultdict(lambda:[0.,0.])
        for r in rows:
            theme = r['theme']
            if theme:
                dist[ALIASES.get(theme,theme)][int(r['relation']=='partial')] += float(r['ratio'])
            parts.append(Segment(item=r['item'],ratio=r['ratio'],amount=r['revenue'],theme=theme,
                relation=r['relation'] or 'unknown',status=r['status'] or 'unknown',reason=r['reason'],
                cell=r['cell'],kind=r['kind']))
        shares[code] = dict(dist)
        companies[code] = Company(code=code,name=first['name'],receipt=first['receipt'],
            total=first['total'],currency=first['currency'],segments=parts)
        evidence[code] = Evidence(code=code,receipt=first['receipt'],quotes=quotes[code])
    return companies,shares,evidence,by_company


def series_for(points, theme, shares):
    series, moves = [], []
    previous = None
    for day,positions in points:
        stock = sum(h['weight'] or 0 for h in positions)
        if stock<=0 or any(h['weight'] is None or h['weight']<0 for h in positions):
            continue
        stock = float(stock)
        now, unknown = {}, 0.
        for h in positions:
            code, w = h['code'],float(h['weight'])
            dist = shares.get(code,{})
            members = (theme,) if isinstance(theme, str) else theme
            direct = sum(dist[t][0] for t in members if t in dist)
            partial = sum(dist[t][1] for t in members if t in dist)
            unknown += max(0,1-sum(sum(pair) for pair in dist.values()))*w
            now[code]=(h['name'],w,w*direct,w*partial)
        d = sum(a[2] for a in now.values())
        p = sum(a[3] for a in now.values())
        point = dict(date=day,stock_pct=stock,direct=d,partial=p,unconfirmed=unknown,purity=d/stock*100,n=len(now))
        if previous is not None:
            prev = series[-1]
            changes = []
            for code in sorted(now.keys() | previous.keys()):
                name = (now.get(code) or previous[code])[0]
                _,wa,da,pa = previous.get(code,(name,0,0,0))
                _,wb,db,pb = now.get(code,(name,0,0,0))
                dd = 100*(db/stock-da/prev['stock_pct'])
                dp = 100*(pb/stock-pa/prev['stock_pct'])
                if wa!=wb or dd or dp:
                    changes.append([code,name,wa,wb,dd,dp])
            changes.sort(key=lambda x:-abs(x[4]))
            moves.append({'from':prev['date'],'to':day,'delta_purity':point['purity']-prev['purity'],
                'added':[now[c][0] for c in sorted(now.keys()-previous.keys())],
                'removed':[previous[c][0] for c in sorted(previous.keys()-now.keys())],
                'n_changed':sum(x[2]!=x[3] for x in changes),'top':[x[:5] for x in changes[:5]],
                'all':[x[1:] for x in changes if x[4] or x[5]]})
        previous = now
        series.append(point)
    return dict(series=series,moves=moves)


def metrics(row, cap):
    """Basket detail ratios. Missing inputs stay absent."""
    revenue,op,assets,debt = (row.get(k) for k in ('revenue','op','assets','debt'))
    result = {}
    if revenue and op is not None:
        result['om'] = op/revenue
    if op is not None:
        result['op'] = op
    if assets is not None and debt is not None and assets>debt:
        result.update(dr=debt/(assets-debt), pbr=cap/(assets-debt))
    return result


def basket(day,period,prices,companies,shares,financials=()):
    by_code = {r['code']:r for r in financials}
    stocks = {}
    for q in prices:
        c = q['code']
        if c not in companies or not q['price'] or q['price']<=0 or not q['cap'] or q['turnover'] is None:
            continue
        def change(k):
            return q['price']/q[k]-1 if q[k] else None
        stocks[c]=dict(n=companies[c].name,s=shares[c],p=q['price'],c=q['cap'],v=q['turnover'],
                       r1=change('prev1'),r3=change('prev3'),ry=change('first_price'),
                       fin=companies[c].segments[0].kind.startswith('finance_'))
        if not stocks[c]['fin'] and c in by_code:
            f = metrics(by_code[c],q['cap'])
            if f:
                stocks[c]['f'] = f
    dates = prices[0] if prices else {}
    return Basket(date=dates.get('d',day),d1=dates.get('m1'),d3=dates.get('m3'),
                  fin_period=financials[0]['period'] if financials else period,
                  themes=sorted({k for m in shares.values() for k in m}),co=stocks)


class ExplorerService:
    def __init__(self, days, run, funds, holdings, sales, prices, financials=()):
        self.day = day = days[-1]
        self.period = period = run['period'] if run else None
        companies,shares,self.evidence,raw = classify_items(sales)
        counts = Counter(t for m in shares.values() for t in m)
        by_fund = defaultdict(lambda:defaultdict(list))
        for h in holdings:
            by_fund[h['fund']][h['day']].append({k:h[k] for k in ('code','name','weight')})
        etfs, history, summary, self.details = [], {}, [], {}
        for f in funds:
            code = f['code']
            positions = by_fund[code].get(day,[])
            if not positions:
                continue
            points = sorted(by_fund[code].items())
            groups,history[code]=[],{}
            bases = theme_bases(code, f['themes'])
            for theme, members in bases.items():
                data = series_for(points,members,shares)
                count = counts[theme] if len(members)==1 else sum(
                    any(t in dist for t in members) for dist in shares.values())
                if not data['series'] or data['series'][-1]['date']!=day:
                    continue
                history[code][theme] = data
                pt = data['series'][-1]
                groups.append(Group(group=theme,members=members,**{k:pt[k] for k in ('direct','partial','stock_pct','unconfirmed')},
                    other_theme=max(0,pt['stock_pct']-pt['direct']-pt['partial']-pt['unconfirmed']),
                    na=f['eligibility']!='포함',thin=count<25,tag_companies=count))
            etfs.append(Fund(code=code,name=f['name'],issuer=f['manager'],listed=f['listed'],
                index=f['benchmark'],target=f['eligibility'],groups=groups,holdings=positions,rules=rules(f)))
            rows = [dict(h,sales=[{k:r[k] for k in ('item','parent','ratio','status','receipt','theme')}
                    for r in raw.get(h['code'],[])]) for h in positions]
            info = {k:f[k] for k in ('code','name','themes','manager','benchmark','mode','eligibility')}
            info['calculation_themes'] = [' + '.join(m) for m in bases.values()]
            info.update(estimate('|'.join(t for members in bases.values() for t in members),rows))
            if f['eligibility']!='포함':
                info['purity']=None
                for h in rows:
                    h['contribution']=None
            info.update(count=len(rows),covered=sum(bool(h['sales']) for h in rows),
                        top=sum((h['weight'] for h in rows[:10]),Decimal(0)) if all(h['weight'] is not None for h in rows[:10]) else None,
                        leader=rows[0]['name'])
            summary.append(info)
            self.details[code]=rows
        self.index=dict(day=day,period=period,funds=summary)
        self.explorer=Explorer(day=day,period=period,model=run['model'] if run else '',
            version=str(run['run_id']) if run else '',funds=etfs,companies=companies,aliases=ALIASES)
        self.history=History(dates=days,etfs=history)
        self.basket=basket(day,period,prices,companies,shares,financials)