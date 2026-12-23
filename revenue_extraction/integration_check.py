"""Validate group and subsidiary scopes separately. All amounts come from source cells."""
from collections import Counter
from html import escape
from hashlib import sha256
from table_search50 import SCALES,currency_of
from detail_limits import rounding_limit,parts_limit,total_scale,source_scale


def check_recovered(x, parts):
    """Use the same consolidated reconciliation as the standard stage-three path."""
    refs=[(p['table'],p['value']) for p in parts]
    if not refs or len(set(refs))!=len(refs):
        raise ValueError('원본 셀 중복 또는 누락')
    parents={f'S{i}':dict(name=p['name'],source=p['krw'])
             for i,p in enumerate(parts,1) if not p['adjustment']}
    if not parents or any(p['source']<0 for p in parents.values()):
        raise ValueError('사업부 금액 확인 필요')
    return integrate(dict(x,parents=parts),dict(rows={},parents=parents,bridge=None,currency=x.get('currency','KRW')),[])


def integrate(x,data,decisions):
    currency=x.get('currency','KRW')
    if (data.get('currency','KRW')!=currency or currency not in ('KRW','USD','CNY')
        or any(currency_of(p['unit'])!=currency for p in x['parents'])
        or any(currency_of(t['unit'])!=currency for t in data.get('tables',{}).values())):
        raise ValueError('통화 불일치')
    refs=data['rows']
    if Counter(v['ref'] for v in decisions)!=Counter(list(refs)):
        raise ValueError('missing, repeated or invented cell')
    bridge={v['id']:v for v in (data['bridge'] or {}).get('rows',[])}
    parents=data['parents']
    if bridge and set(bridge)!=set(parents):
        raise ValueError('partial basis conversion')
    held={(d['parent']['table'],d['parent']['value']) for d in x.get('details',[]) if d.get('parent_only')}
    parent_only={f'S{i}' for i,p in enumerate(x['parents'],1) if (p.get('table'),p.get('value')) in held}
    rows=[]
    for v in decisions:
        ref,sid=v['ref'],v['segment']
        if sid!='unknown' and sid not in parents:raise ValueError('unknown segment')
        src=refs[ref]
        tid=ref.split(':')[0]
        is_affiliate=any(role!='detail' for _,role in src['prior'])
        independent=any(s==sid and role=='detail' for s,role in src['prior'])
        if sid=='unknown' or v['role']!='main':
            reason='귀속 보류' if sid=='unknown' else '대체·중첩·조정 또는 제외'
        elif sid in parent_only:
            reason='기타 합산 30% 이상 · 사업부 유지'
        elif is_affiliate or src['owner'] or v['basis']=='subsidiary':
            reason='법인 기준 · 그룹 금액으로 환산 불가'
        elif not independent or v['basis']=='unknown' or src['krw']<0:
            reason='범위 또는 귀속 검토'
        elif v['basis']!='source' and not bridge:
            reason='매출 기준 대조 미완료'
        else:
            reason=''
        rows.append(dict(ref=ref,table=tid,segment=sid,basis=v['basis'],role=v['role'],
                         why=v['why'],**src,hold=reason,scale=SCALES[data['tables'][tid]['unit']]))
    groups=[]
    for sid,p in parents.items():
        b=bridge.get(sid)
        target=b['external'] if b else p['source']
        original_scale=source_scale(x['parents'][int(sid[1:])-1])
        items=[v for v in rows if v['segment']==sid and not v['hold']]
        adj=0
        if items:
            # Do not fill any gap using another table or an estimated elimination.
            bases={v['basis'] if not b or v['basis']!='source' else 'gross' for v in items}
            reason=''
            if len(bases)>1 or len({v['table'] for v in items})>1:
                reason='복수 기준 또는 대체표 중복 위험'
            else:
                gross=b and 'gross' in bases
                from_source=all(v['basis']=='source' for v in items)
                expected=p['source'] if from_source else b['gross'] if gross else target
                gap=sum(v['krw'] for v in items)-expected
                parent_unit=b['unit_won'] if b and not from_source else original_scale
                if abs(gap)>rounding_limit(parent_unit,(v['scale'] for v in items)):
                    reason='세부합 검산 불일치'
                elif gross and b['signed_internal'] is None and expected!=target:
                    reason='외부매출만 검증 · 내부거래 배분 보류'
                elif gross:
                    adj=b['signed_internal'] or 0
            if reason:
                for v in items:v['hold']=reason
                items=[]
        groups.append(dict(id=sid,name=p['name'],source=p['source'],bridge=b,parent_only=sid in parent_only,
                           final=target,source_scale=original_scale,parts=[v['ref'] for v in items],adjustment=adj))
    elimination=0 if bridge else sum(p['krw'] for p in x['parents'] if p['adjustment'])
    total=sum(g['final'] for g in groups)+elimination
    gap=total-x['total']
    # External totals replace the original ledger, including its adjustment cells.
    limit=(rounding_limit(total_scale(x),(v['unit_won'] for v in bridge.values()))
           if bridge else parts_limit(total_scale(x),x['parents']))
    if abs(gap)>limit:raise ValueError('group total mismatch')
    return dict(code=x['code'],company=x['company'],company_total=x['total'],currency=currency,
                basis='순매출' if bridge else '사업부 원표',groups=groups,elimination=elimination,
                total=total,gap=gap,rows=rows)


def report(frozen,r):
    unit='원' if r.get('currency','KRW')=='KRW' else r['currency']
    def number(n):
        if unit!='원' and n is not None:return f'{n:,}'
        return '—' if n is None else f'{n/1000000:,.3f}'.rstrip('0').rstrip('.')
    def table(headers,lines):
        def row(tag,items):
            return '<tr>'+''.join(f'<{tag}>{escape(str(item))}</{tag}>' for item in items)+'</tr>'
        return '<div><table>'+row('th',headers)+''.join(row('td',line) for line in lines)+'</table></div>'
    lines=[]
    names={g['id']:g['name'] for g in r['groups']}
    names['unknown']='미확인'
    for g in r['groups']:
        b=g['bridge'] or {}
        lines.append([g['name'],number(g['source']),number(b.get('gross')),number(b.get('signed_internal')),
                      number(g['final']),b.get('bridge','—'),len(g['parts'])])
    if r['elimination']:lines.append(['연결조정','—','—','—',number(r['elimination']),'원표',0])
    lines.append(['합계','','','',number(r['total']),'',''])
    page=['''<!doctype html><html lang="ko"><meta charset="utf-8"><title>3차 매출 통합</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>body{font:15px/1.55 system-ui;margin:4%;color:#16364a}h2{margin-top:32px}
    div{overflow:auto}table{border-collapse:collapse;width:100%}td,th{padding:9px;text-align:right;
    border-bottom:1px solid #d3e2e7;white-space:nowrap}td:first-child,th:first-child{text-align:left}
    td:last-child{white-space:normal;min-width:100px}th{background:#195367;color:white}
    tr:nth-child(even){background:#f1f6f7}tr:hover{background:#ffefc7}summary{cursor:pointer}
    p{color:#3a596c}small{overflow-wrap:anywhere}</style><body>''',
    f'<h1>{escape(r["company"])} · 3차 매출 통합</h1>',
    f'<p>2026년 1~9월 연결 · 단위 {"백만원" if unit=="원" else unit} · 공시 {escape(r["receipt"])} · 3차 추정 비용 USD {r["estimate_usd"]:.6f}</p>',
    '<h2>그룹 합계에 반영한 금액</h2>',
    table(['사업부','2차 원액','대조표 총매출','내부거래','최종 '+r['basis'],'근거','세부 반영 건수'],lines),
    f'<p>전사 원액 {r["company_total"]:,} {unit} · 합계와의 차이 {r["gap"]:+,} {unit} (표시 단위 반올림 허용 범위 내)</p>',
    '<p>순매출은 총매출에 부호가 있는 내부거래를 한 번 반영한 금액입니다. 법인별 매출과 미확인 차액은 그룹 합계에 더하지 않습니다.</p>']
    roles=dict(main='대표',alternate='대체',overlap='중첩',adjustment='조정',exclude='제외')
    def show(v):
        return [names[v['segment']],v['owner'],v['label'].split(' / ')[0],number(v['krw']),
                v['ref'],roles[v['role']],v['hold'] or '세부 반영',v['why']]
    headers=['사업부','법인','항목','금액','셀','구분','처리','판단 근거']
    changed=[v for v in r['rows'] if any(s!=v['segment'] and role=='detail' for s,role in v['prior'])]
    if changed:
        page.append('<h2>2차 세부표에서 귀속이 바뀐 항목</h2>'+table(headers,[show(v) for v in changed]))
    for sid,name in names.items():
        items=[show(v) for v in r['rows'] if v['segment']==sid]
        if items:page.append('<h2>'+escape(name)+'</h2>'+table(headers,items))
    page.append('<small>'+escape(frozen.name)+'</small></body></html>')
    buf=''.join(page).encode()
    path=frozen.parent/('report-'+sha256(buf).hexdigest()+'.html')
    path.write_bytes(buf)
    return path
