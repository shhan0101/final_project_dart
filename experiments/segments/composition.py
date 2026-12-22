"""ETF analysis only. Company weights do not alter the accounting reconciliation."""
from collections import defaultdict
from fractions import Fraction
from html import escape
from hashlib import sha256
import csv
from detail_limits import rounding_limit,too_much_missing


def theme_rows(result,parts):
    """Distribute positive revenue only. Keep eliminations in the accounting ledger."""
    mix=weights(result,[])
    return [dict(name=g['name'],krw=g['parent'],weight=g['weight'],
                 kind=p['kind'],table=p['table'],cell=p['value'],label=p.get('label',''))
            for g in mix['groups'] for p in [parts[int(g['segment'][1:])-1]]]


def weights(r,decisions):
    kinds={v['ref']:v['kind'] for v in decisions}
    groups=r['groups']
    net=all(g['bridge'] for g in groups)
    base=sum(g['final'] for g in groups)
    if base<=0 or any(g['final']<0 for g in groups):
        raise ValueError('nonpositive weight basis')
    if len(kinds)!=len(r['rows']) or len(kinds)!=len(decisions):
        raise ValueError('duplicate or missing references')
    owners=defaultdict(set)
    for v in r['rows']:
        v['kind']=kinds[v['ref']]
        v['used_for_weight']=False
        v['weight_note']='미선택 · '+v['role']
        if v['owner'] and v['role']=='main':
            owners[v['owner']].add(v['table'])
    summary=[]
    for g in groups:
        sid=g['id']
        parent=Fraction(g['final'],base)
        gross=g['bridge']['gross'] if net else g['source']
        direct=defaultdict(list)
        proxy=[]
        for v in r['rows']:
            if v['segment']!=sid or v['role']!='main' or v['krw']<=0:
                continue
            if g.get('parent_only'):
                v['weight_note']='기타 합산 30% 이상 · 사업부 유지'
                continue
            affiliate=v['owner'] or any(role!='detail' for _,role in v['prior'])
            if affiliate:
                assignments={s for s,role in v['prior'] if role!='detail' and s!='unknown'}
                if assignments and assignments!={sid}:
                    v['weight_note']='법인 귀속 판단 충돌 · 보류'
                    continue
                if (v['owner'] and len(owners[v['owner']])==1 and v['basis']=='subsidiary'
                        and not any(role in ('overlap','adjustment','exclude') for _,role in v['prior'])):
                    proxy.append(v)
            elif (sid,'detail') in map(tuple,v['prior']) and v['basis'] in ('source','gross','net'):
                if v['basis']=='net' and not net:
                    continue
                direct[(v['table'],v['basis'])].append(v)
        options=[]
        over=False
        incomplete=False
        for (_,basis),items in list(direct.items())+[(('','subsidiary'),proxy)]:
            denom={'net':g['final'],'source':g['source']}.get(basis,gross)
            if not items or denom<=0:continue
            total=sum(v['krw'] for v in items)
            scale=g['bridge']['unit_won'] if net and basis!='source' else g['source_scale']
            if abs(total-denom)<=rounding_limit(scale,(v['scale'] for v in items)):
                # Keep the original amounts and parent weight. Normalize only this split.
                denom=total
            elif total>denom:
                over=True
                continue
            elif too_much_missing(denom-total,denom):
                incomplete=True
                for v in items:v['weight_note']='미분류 잔액 30% 이상'
                continue
            specific=sum(v['krw'] for v in items if v['kind']=='specific')
            if not specific:
                for v in items:v['weight_note']='구체적 제품·서비스 근거 부족'
                continue
            score=(basis!='subsidiary',Fraction(specific,denom),Fraction(total,denom),basis=='net')
            options.append((score,basis,denom,items))
        if options:
            _,basis,denom,chosen=max(options,key=lambda v:v[0])
            status={'subsidiary':'법인 구성 추정','net':'순매출 구성','gross':'총매출 구성','source':'원표 구성'}[basis]
        else:
            basis,denom,chosen='none',g['final'],[]
            status='미분류 잔액 30% 이상' if incomplete else '범위 초과 · 보류' if over else '세부 미확보'
            if g.get('parent_only'):
                status='기타 합산 30% 이상 · 사업부 유지'
        parts=[]
        remaining=denom
        for v in chosen:
            v['used_for_weight']=True
            v['weight_note']=status
            share=Fraction(v['krw'],denom)
            remaining-=v['krw']
            parts.append(dict(ref=v['ref'],label=v['label'],owner=v['owner'],kind=v['kind'],
                              amount=v['krw'],within=float(share),weight=float(parent*share)))
        if remaining or not chosen:
            share=Fraction(remaining,denom) if denom else Fraction(1)
            parts.append(dict(ref='',label='미분류 잔여' if chosen else '사업부 유지',owner='',
                              amount=None,kind='unallocated',within=float(share),weight=float(parent*share)))
        if abs(sum(p['within'] for p in parts)-1)>1e-10:raise ValueError('segment weight mismatch')
        summary.append(dict(segment=sid,name=g['name'],parent=g['final'],weight=float(parent),
                            basis=basis,denominator=denom,status=status,parts=parts))
    if abs(sum(p['weight'] for g in summary for p in g['parts'])-1)>1e-10:
        raise ValueError('company weight mismatch')
    return dict(method='그룹 순매출' if net else '조정 전 사업부 원액 정규화',
                base=base,groups=summary)


def report(frozen,result):
    from disclosed_report import table
    mix=result['composition']
    currency=result.get('currency','KRW')
    unit='원' if currency=='KRW' else currency
    display='억원' if currency=='KRW' else currency
    pct=lambda v:f'{v:.2%}'
    amount=lambda v:'—' if v is None else (f'{v/100000000:,.2f}' if currency=='KRW' else f'{v:,}')
    labels=dict(other='공시 기타',broad='포괄 항목',specific='세부 항목',unallocated='미분류')
    names={g['segment']:g['name'] for g in mix['groups']}
    names['unknown']='미확인'
    rows=[['사업부','사업부 기준액(원)','전사 내 사업부 비중','구성비 분모(원)','법인','항목','공시금액(원)',
           '사업부 내 비중','전사 내 비중','분류','선택 기준','셀']]
    rows[0]=[v.replace('(원)',f'({unit})') for v in rows[0]]
    summary=[['사업부',f'기준액 ({display})','전사 비중','세부 항목','포괄 항목','공시 기타','미분류','구성 기준']]
    blocks=[]
    totals=defaultdict(float)
    for g in mix['groups']:
        parts=[['법인','제품·서비스',f'공시액 ({display})','부문 내','전사 내','구분','공시 셀']]
        by_kind=defaultdict(float)
        for p in g['parts']:
            label=labels[p['kind']]
            totals[p['kind']]+=p['weight']
            by_kind[p['kind']]+=p['weight']
            parts.append([p['owner'] or '—',p['label'],amount(p['amount']),pct(p['within']),pct(p['weight']),label,p['ref']])
            rows.append([g['name'],g['parent'],g['weight'],g['denominator'],p['owner'],p['label'],p['amount'],
                         p['within'],p['weight'],label,g['status'],p['ref']])
        summary.append([g['name'],amount(g['parent']),pct(g['weight']),*[pct(by_kind[k]) for k in
                        ('specific','broad','other','unallocated')],g['status']])
        blocks.append(f"<h2>{escape(g['name'])} · {pct(g['weight'])}</h2><p>{g['status']} · 구성비 분모 {amount(g['denominator'])} {display}</p>"+table(parts))
    summary.append(['합계',amount(mix['base']),'100.00%',*[pct(totals[k]) for k in
                    ('specific','broad','other','unallocated')],'반올림 전 기준'])
    audit=[['셀','판정 사업부','항목','반영 상태','모델 판단 근거']]
    for v in result['rows']:
        audit.append([v['ref'],names[v['segment']],v['label'],v['weight_note'],v['why']])
    with (frozen.parent/'weights.csv').open('w',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows([("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v)
                                 for v in row] for row in rows)
    text=('사업부 비중은 그룹 순매출 기준입니다. 법인별 제품 공시액을 사업부 총매출로 나눈 비율을 사업부 비중에 곱했습니다. '
          '법인과 그룹의 연결 범위와 내부거래 차이가 있어 이 비중은 추정치입니다. 법인 금액은 그룹 순매출에 합산하지 않습니다.'
          if result['basis']=='순매출' else
          '사업부별 외부매출 분리가 확인되지 않아 조정 전 사업부 매출 합계를 100%로 두었습니다. 내부거래가 포함된 구성비입니다.')
    html='''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>사업부별 매출 구성</title><style>body{font:15px/1.6 system-ui;color:#173348;margin:4% auto;padding:0 3%;max-width:1340px}
    header{background:#14354a;color:white;padding:22px;border-radius:12px}h1,h2{margin:0}h2{margin-top:30px}
    div{overflow:auto}table{width:100%;border-collapse:collapse}th{background:#10655e;color:white;white-space:nowrap}
    td,th{border-bottom:1px solid #dde7ed;text-align:right;padding:9px}td:first-child,td:nth-child(2){text-align:left}
    td:nth-child(n+3){white-space:nowrap}details td:last-child{white-space:normal;min-width:220px}tr:nth-child(even){background:#f0f6f8}
    summary{cursor:pointer;font-weight:bold}details{margin-top:32px}small{overflow-wrap:anywhere}</style><body>'''
    html+=f"<header>2026년 1~9월 · ETF 테마 분석용<h1>{escape(result['company'])} 매출 구성</h1>{mix['method']} · 전사 공시액 {amount(result['company_total'])} {display} · 3차 비용 추정 USD {result['estimate_usd']:.7f}</header>"
    html+='<p>'+text+'</p><p>아래 요약 비율은 모두 전사 기준입니다. 공시 기타와 설명되지 않은 잔여 비중은 분리했습니다. 미분류에 새 매출액을 부여하지 않았습니다.</p>'
    html+=table(summary)+''.join(blocks)+'<details><summary>선정·보류 근거 전체 보기</summary>'+table(audit)+'</details>'
    html+=f"<small>DART {result['receipt']} · {frozen.name}</small></body></html>"
    path=frozen.parent/'weights.html'
    path.write_text(html,encoding='utf8')
    return path
