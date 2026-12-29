"""Conditional integration of frozen stage-two evidence, one issuer at a time."""
from report_period import ACTIVE as PERIOD_SPEC
import sys
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
import re
from hashlib import sha256
from batch33_start import read,folder
from detail_pilot import filing,amount,save,SCALES,flat,is_other
from external_pilot import check as check_bridge
from detail_limits import rounding_limit,total_scale,source_scale
from table_search50 import currency_of

def eligible(x):
    return (x.get('level')=='SEGMENT' and x.get('checked') and x.get('scope') in ('연결','별도')
            and x.get('currency','KRW') in ('KRW','USD','CNY') and bool(x.get('parents')))


def code_bridge(x,tabs,parents):
    """Use only a complete, reproducible DART matrix if no agent bridge exists."""
    from segment_basis import basis_search
    state=x.get('basis') or {}
    if state.get('status') not in ('verified','external_only'):
        return None
    keys=[p['value'] for p in parents.values()]
    if not keys or len(set(keys))!=len(keys):
        raise ValueError('사업부 근거 셀 중복')
    current=basis_search(x['parents'],tabs,x['total'],total_scale(x))
    if current['status']!=state['status'] or current['segments']!=state['segments']:
        raise ValueError('외부매출 원문 재검산 실패')
    rows=[]
    used=set()
    for sid,p in parents.items():
        v=current['segments'][p['value']]
        ext,internal=v['external'],v['internal']
        if not ext or v['name']!=p['name'] or v['source']['krw']!=p['krw']:
            raise ValueError('외부매출 근거 누락')
        t=tabs[int(ext['table'][1:])]
        unit=SCALES[t.unit]
        ref=ext['table']+':'+ext['cell']
        if ref in used or t.id!=ext['table'] or ext['krw']<0:
            raise ValueError('외부매출 근거 오류')
        used.add(ref)
        signed=None
        if internal:
            signed=-abs(internal['krw'])
            if abs(p['krw']+signed-ext['krw'])>rounding_limit(source_scale(p),[unit,unit]):
                raise ValueError('내부거래 대사 불일치')
        rows.append(dict(id=sid,name=p['name'],original=p['krw'],gross=p['krw'],
                         external=ext['krw'],bridge=ref,unit_won=unit,signed_internal=signed,
                         internal_ref=internal['table']+':'+internal['cell'] if internal else None))
    total=sum(row['external'] for row in rows)
    if abs(total-x['total'])>rounding_limit(total_scale(x),(row['unit_won'] for row in rows)):
        raise ValueError('외부매출 합계 불일치')
    return dict(status='complete',method='code_'+state['status'],rows=rows,
                external=total,gap=total-x['total'])


def evidence(x,dest):
    tabs=filing(x)
    parents={f'S{i}':p for i,p in enumerate(x['parents'],1) if not p['adjustment']}
    def cell(ref):
        tid,key=ref.split(':')
        t=tabs[int(tid[1:])]
        if t.id!=tid or not t.grid or currency_of(t.unit)!=x.get('currency','KRW'):
            raise ValueError(ref)
        return amount(t,key)
    for p in x['parents']:
        refs=p.get('sources') or [dict(table=p['table'],cell=p['value'],sign=1)]
        if sum(cell(v['table']+':'+v['cell'])*v['sign'] for v in refs)!=p['krw']:
            raise ValueError('원표 금액 불일치')
    calls={}
    for c in x['calls']:
        if c['role']!='external':
            continue
        if not re.fullmatch(r'[0-9a-f]{64}-[0-9a-f]{64}\.json',c['file']):
            raise ValueError('unexpected call path')
        rec=read(dest/'calls'/c['file'])
        if rec['status']=='completed':
            calls[c['role']]=rec['input']
    bridge=(x.get('basis') or {}).get('crosscheck')
    if bridge:
        for row in bridge['rows']:
            cell(row['bridge'])
            cell(row['corroboration'])
        decisions=[{k:r[k] for k in ('id','bridge','corroboration','reason')} for r in bridge['rows']]
        verified=check_bridge(dict(decisions=decisions),tabs,x,parents,calls['external']['groups'])
        if verified!=bridge:
            raise ValueError('교차검산 재현 실패')
    else:
        bridge=code_bridge(x,tabs,parents)
    refs={}
    def add(ref,label,krw,sid,role,owner=''):
        if cell(ref)!=krw:
            raise ValueError('원문 셀 불일치 '+ref)
        item=refs.setdefault(ref,dict(label=label,krw=krw,owner=owner,prior=[]))
        item['prior'].append([sid,role])
    for detail in x['details']:
        sid=next(k for k,p in parents.items() if p==detail['parent'])
        basis=detail.get('basis','source')
        if detail['children'] and basis=='net':
            net=next((r for r in (bridge or {}).get('rows',[]) if r['id']==sid),None)
            ref=detail['basis_ref']
            if not net or net['external']!=detail['basis_amount'] or net['bridge']!=ref['table']+':'+ref['cell']:
                raise ValueError('세부 외부매출 기준 불일치')
        for c in detail['children']:
            add(c['table']+':'+c['value'],c['name'],c['krw'],sid,'detail')
            refs[c['table']+':'+c['value']]['detail_basis']=basis
    info={}
    for ref in refs:
        tid=ref.split(':')[0]
        if tid in info:continue
        t=tabs[int(tid[1:])]
        info[tid]=dict(section=t.section,context=t.pre[-220:],unit=t.unit,header=t.grid[:2])
    held=[sid for sid,p in parents.items() if any(
        d.get('parent_only') and d['parent']==p for d in x['details'])]
    extra={k:x[k] for k in ('currency','operating_revenue') if x.get(k) and x[k]!='KRW'}
    return dict(company=x['company'],code=x['code'],scope=x['scope'],period=PERIOD_SPEC.end[:4]+'-01/'+PERIOD_SPEC.end[-2:],**extra,
                total=x['total'],parents={k:dict(name=p['name'],source=p['krw']) for k,p in parents.items()},
                bridge=bridge,tables=info,rows=refs,parent_only=held)


def item_kind(label):
    if is_other(label):
        return 'other'
    if re.fullmatch(r'(제품|상품|용역|서비스)(매출액?|수익)?',flat(label)):
        return 'broad'
    return 'specific'


def detail_decisions(data):
    # Only direct, uniquely assigned cells from stage two can enter the mix.
    held=set(data.get('parent_only',[]))
    decisions=[]
    for ref,row in data['rows'].items():
        direct=[sid for sid,role in row['prior'] if role=='detail']
        if len(direct)>1:
            raise ValueError('duplicate detail across segments')
        sid=direct[0] if direct else 'unknown'
        use=bool(direct and sid not in held and not row['owner'] and len(row['prior'])==1)
        decisions.append(dict(ref=ref,segment=sid,kind=item_kind(row['label']),
            role='main' if use else 'exclude',basis=row.get('detail_basis','source') if use else 'unknown',
            why='② 검산 세부표 유지' if use else '상위 사업부 유지'))
    return decisions


def run(dest,code,live=False):
    if not re.fullmatch('[0-9A-Z]{6}',code):raise ValueError('code')
    cfg,=dest.glob('config-*.json')
    settings=read(cfg)
    if settings['cohort']['period']!=PERIOD_SPEC.context:raise ValueError('period')
    src,=cfg.with_suffix('').glob(code+'-*.json')
    x=read(src)
    if x['code']!=code:raise ValueError('code mismatch')
    if x['level']=='REVIEW' or (x.get('errors') and not eligible(x)):
        from recover_stage3 import recover
        result=recover(x,dest)
        frozen=save(dest/'recovery3'/code,'result',result)
        print(result['status'],frozen)
        return frozen
    if not eligible(x):
        print(code,'3차 대상 아님')
        return
    data=evidence(x,dest)
    path=dest/'composition'/code
    decisions=detail_decisions(data)
    from integration_check import integrate
    from composition import InvalidWeightBasis,weights,report
    result=integrate(x,data,decisions)
    try:
        result['composition']=weights(result,decisions)
    except InvalidWeightBasis:
        held = dict(code=code, source=src.name, receipt=x['receipt'], filing_sha=x['filing_sha'],
                    status='REVIEW', reason='음수 사업부 또는 비중 분모 0 이하', groups=result['groups'])
        frozen = save(dest/'weight_review'/code, 'held', held)
        print(code, held['reason'], frozen)
        return frozen
    result.update(source=src.name,decision=None,selection_mode='python_only',filing_sha=x['filing_sha'],receipt=x['receipt'],
                  basis_method=(data['bridge'].get('method','crosscheck') if data['bridge'] else 'source'),
                  model=None,usage=None,estimate_usd=0,detail_errors=x.get('errors',[]),
                  scripts={n:sha256((trial.HERE/n).read_bytes()).hexdigest()
                           for n in ('stage3.py','integration_check.py','composition.py','segment_basis.py','detail_limits.py')})
    frozen=save(path,'frozen',result)
    print(frozen)
    print(report(frozen,result))
    return frozen


def run_checked(dest, code, live=False):
    """Quarantine per-filing verification failures in large ETF runs."""
    try:
        return run(dest,code,live)
    except ValueError as exc:
        cfg,=dest.glob('config-*.json')
        if not read(cfg)['cohort'].get('holdings'):
            raise
        src,=cfg.with_suffix('').glob(code+'-*.json')
        x=read(src)
        if x['code']!=code:
            raise
        held=dict(code=code,receipt=x['receipt'],filing_sha=x['filing_sha'],source=src.name,
                  reason='3차 검산 실패 · '+str(exc)[:160],status='REVIEW')
        print(code,held['reason'],flush=True)
        return save(dest/'stage3_review'/code,'held',held)


if __name__=='__main__':
    run(folder(),sys.argv[2],trial.LIVE)
