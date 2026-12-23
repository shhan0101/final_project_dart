"""One gate: reconcile disclosed revenue first. Only unresolved filings need stage one."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from table_search50 import currency_of,reporting_unit,SCALES
from detail_limits import parts_limit, total_scale
import json, re, subprocess, sys

HERE=Path(__file__).resolve().parent


def reporting_prompt(prompt, row):
    row=row or {}
    currency=row.get('currency','KRW')
    if currency not in ('KRW','USD','CNY'):raise ValueError('unsupported currency')
    if row.get('operating_revenue') or (row.get('total_source') or {}).get('operating_check'):
        prompt=prompt.replace('사업부문별 매출','사업부문별 영업수익').replace('매출액','영업수익')
        prompt=('전사 기준은 손익계산서 첫 행의 영업수익이다. 매출은 이 영업수익과 동일 범위의 '
                '사업별 수익을 뜻한다. 영업이익, 영업비용, 실제 매출총이익은 제외한다.\n'+prompt)
    if currency!='KRW':
        prompt=prompt.replace('외화 제외','다른 통화 제외')
        prompt=(f'공시 통화는 {currency}이다. krw, won 필드도 {currency} 기준이다. '
                '다른 통화는 제외하고 표시 단위만 맞춘다. 환산하지 않는다.\n'+prompt)
    return prompt

def source(f, sign=1):
    return dict(table=f['table'],cell=f['cell'],unit=f['unit'],scale=f['scale'],
                raw=f['raw'],amount=f['won'],sign=sign,context=f.get('ctx',''))


def part(name,refs,adjustment=False):
    first=refs[0]
    return dict(name=name,table=first['table'],value=first['cell'],unit=first['unit'],
                adjustment=adjustment,krw=sum(f['amount']*f['sign'] for f in refs),sources=refs)


def verify(parts,total,precision):
    if total is None or not any(not p['adjustment'] for p in parts):
        raise ValueError('사업부 또는 전사 매출 미확보')
    cells=[f for p in parts for f in p['sources']]
    if len({(f['table'],f['cell']) for f in cells})!=len(cells):
        raise ValueError('중복 셀')
    for p in parts:
        if not p['sources'] or sum(f['amount']*f['sign'] for f in p['sources'])!=p['krw']:
            raise ValueError('셀 합계 불일치')
    gap=sum(p['krw'] for p in parts)-total
    if abs(gap)>parts_limit(precision,parts):
        raise ValueError('전사 검산 불일치 '+str(gap))
    return gap


def final_adjustment(parts, row, precision, *, blocked=False):
    """Only one preselected DART revenue cell may close a positive excess."""
    review = row.get('discontinued') or {}
    candidate = review.get('fallback')
    if not candidate or blocked or not parts or not row.get('total'):
        return None
    if (review.get('stock'), review.get('receipt'), review.get('scope'),
        review.get('total'), review.get('filing_sha')) != (
            row['code'], row['receipt'], row['scope'], row['total'], row['filing_sha']):
        raise ValueError('중단영업 공시 범위 불일치')
    if currency_of(candidate['unit']) != row.get('currency', 'KRW'):
        return None
    seen = set()
    for p in parts:
        if p.get('discontinued_adjustment') or re.search(r'중단\s*(영업|사업)', p['name']):
            return None
        for s in p.get('sources') or [dict(table=p['table'], cell=p['value'])]:
            if (s['table'], s['cell']) in seen:
                raise ValueError('중복 셀')
            seen.add((s['table'], s['cell']))
    gap = sum(p['krw'] for p in parts) - row['total']
    if gap <= parts_limit(precision,parts) or (candidate['table'], candidate['cell']) in seen:
        return None
    amount = abs(candidate['won'])
    if not amount or abs(gap - amount) > parts_limit(precision + candidate['scale'],parts):
        return None
    adjustment = part('중단영업 매출 차감',
                      [source(candidate, -1 if candidate['won'] > 0 else 1)], True)
    adjustment['discontinued_adjustment'] = dict(
        before=gap, after=gap-amount, source=review['source'],
        basis='독립 매출과 초과액 일치, 사업부 귀속 미확정')
    return adjustment


def plan(filing):
    # Imports stay in the offline worker. The scanner forbids network access.
    from discontinued_scan import collect,stop,DIRECT
    from discontinued_review import reconcile
    from etf_tag_tables import company,split,cross,segment_names,adjname,SEG
    scope,ref,fs=company(filing)
    evidence=collect(filing,probe=False)
    review=reconcile(evidence)
    review.update(filing_sha=filing.get('sha'))
    groups=split(fs,ref)
    if not groups or not groups[0]['passed']:
        groups.extend(cross(fs,ref,defer_discontinued=True))
        groups.sort(key=lambda h:not h['passed'])
    g=groups[0] if groups else None
    total=ref and ref['won']
    row=dict(code=filing['stock'],company=filing['name'],receipt=filing['receipt'],
             scope=scope,filing_sha=filing.get('sha'),total=total,precision=ref and ref['scale'],
             currency=currency_of(ref['unit']) if ref else 'KRW',
             route='stage1',discontinued=review,table=g and g['table'],parents=[])
    if not filing.get('sha'):
        row.update(route='unavailable',reason='대상 기간 공시 없음')
        return row
    if ref:
        row['total_source']=dict(source(ref),code=ref['code'],operating_check=ref.get('operating_check'))
    for g in groups:
        if not ref or g['reason'] or not (g['passed'] or review['fallback']):
            continue
        grouped=defaultdict(list)
        adjustments=[]
        for f in g['parts']:
            if stop(f['dims']):
                adjustments.append(part('중단영업',[source(f)],True))
            else:
                grouped[f['dims'][SEG]].append(source(f))
        labels=segment_names(g['parts'])
        for f in g['extra']:
            grouped[next(iter(f['dims'].values()))].append(source(f))
        for f in g['adjustments']:
            adjustments.append(part(adjname(f),[source(f)],True))
        parts=[part(labels[k],refs) for k,refs in grouped.items()]+adjustments
        applied=[[kind, f['table']+':'+f['cell'], f['won']]
                 for kind in ('parts','adjustments','excluded') for f in g[kind] if stop(f['dims'])]
        try:
            adjustment=final_adjustment(parts,row,ref['scale'],blocked=bool(applied))
            if adjustment:
                parts.append(adjustment)
                applied.append(['fallback',review['source'],adjustment['krw']])
            gap=verify(parts,total,ref['scale'])
        except ValueError as exc:
            row['reason']=str(exc)
        else:
            row.pop('reason',None)
            review.update(applied=applied,selected=g['table'],gap=gap,action='검산 완료, 추가 차감 금지')
            row.update(route='stage2',table=g['table'],parents=parts,gap=gap,notes=g['notes'])
            return row
    if 'reason' not in row:
        row['reason']='전사 매출 미확보' if not ref else '사업부 미확보' if not g else '조정 후 불일치'
    review['tables']=[t for t in evidence['tables'] if DIRECT.search(t['pre']+t['preview'])]
    row['candidate_tables']=list(dict.fromkeys(h['table'] for h in groups))
    return row


def packet_job(packet):
    p=packet['payload']
    return dict(stock=p['code'],name=p['company'],receipt=p['receipt'],index_sha=packet['sha'],
                facts=[],errors=[],kind='분기')


def attach_routes(packets):
    jobs=[packet_job(p) for p in packets]
    proc=subprocess.run([sys.executable,'-X','utf8',str(Path(__file__).resolve())],
        input=json.dumps(jobs).encode(),cwd=HERE,stdout=subprocess.PIPE,check=True)
    for packet,r in zip(packets,json.loads(proc.stdout),strict=True):
        p=packet['payload']
        if (r['code'],r['receipt'],r['filing_sha'])!=(p['code'],p['receipt'],packet['sha']):
            raise ValueError('filing mismatch')
        if r['currency']!='KRW' and r['scope']!=p['scope']:
            raise ValueError('외화 재무제표 범위 불일치')
        if r['currency']=='KRW' and (r['scope']!=p['scope'] or r['total']!=p['total_won']):
            r.update(route='stage1',reason='전사 매출 기준 재확인',parents=[],total=p['total_won'],
                     precision=1,scope=p['scope'],candidate_tables=[])
            r['discontinued']=dict(issue='전사 매출 기준 재확인',notes=[],candidates=[],tables=[])
        packet['revenue']=r


def route_selection(row,r,public,private,ask,select):
    from all_table_candidates import TABLES
    from detail_pilot import original_bytes
    from table_only_preview import render
    from segment_gate import handoff
    row=dict(row,currency=r.get('currency','KRW'))
    if row['currency']!='KRW':
        public['기업 정보']=[*public['기업 정보'],row['currency']+' 기준']
    xml=original_bytes(row).decode('utf-8-sig')
    wanted={r['table']} if r['route']=='stage2' else set(r.get('candidate_tables',[]))
    for i,m in enumerate(TABLES.finditer(xml),1):
        tid='T'+str(i)
        if tid not in wanted:continue
        n=next((n for n,(key,raw,_) in private.items() if key==tid and raw==m[0]),None)
        if n is None:
            n=len(private)+1
            private[n]=(tid,m[0],[])
            public['표'].append({'번호':n,'행':render(m[0])})
        if r['route']=='stage2':
            result=dict(**row,number=n,original_number=n,original_table=tid,original_forced=False,
                        status='reconciled',table=tid,raw=m[0],checked=True,parents=r['parents'],
                        gap=r['gap'],next_step='detail',state=dict(verified=True),
                        route='stage2',discontinued=r['discontinued'])
            check_handoff(result,dict(revenue=r),xml)
            return result
    if r['route']!='stage1':raise ValueError('missing reconciled table')
    if not private:
        return dict(**row,route='stage1',next_step='review',reason='공시 후보 표 없음',
                    number=0,original_number=0,status='missing',checked=False,
                    table=None,raw='',discontinued=r['discontinued'])
    result=handoff(row,public,private,ask,select)
    result.update(route='stage1',currency=row['currency'],discontinued=r['discontinued'],
                  checked=False,next_step='detail')
    return result


def check_identity(row,r):
    if (r.get('discontinued') or {}).get('filing_sha') and row.get('discontinued')!=r['discontinued']:
        raise ValueError('중단영업 근거 불일치')
    for key in ('code','receipt','filing_sha','scope','total','route'):
        if row.get(key)!=r.get(key):
            raise ValueError('handoff mismatch')
    if row.get('currency','KRW')!=r.get('currency','KRW'):
        raise ValueError('handoff currency mismatch')


def check_handoff(row,packet,xml):
    from all_table_candidates import TABLES,Table,clean
    from verify_selected import value
    r=packet['revenue']
    check_identity(row,r)
    parts=row['parents']
    currency=r.get('currency','KRW')
    if row.get('currency','KRW')!=currency or any(
            currency_of(f['unit'])!=currency or SCALES.get(f['unit'])!=f['scale']
            for p in parts for f in p['sources']):
        raise ValueError('handoff currency or unit mismatch')
    if r['route']=='stage2' and (parts!=r['parents'] or row['table']!=r['table']):
        raise ValueError('changed code results')
    gap=verify(parts,row['total'],r['precision'])
    cells={(f['table'],f['cell']):f for p in parts for f in p['sources']}
    tables={tid for tid,_ in cells}
    for i,m in enumerate(TABLES.finditer(xml),1):
        if 'T'+str(i) not in tables:continue
        t=Table(i,m[0],'',clean(xml[max(0,m.start()-1400):m.start()])[-330:],'')
        observed=reporting_unit(t)
        if (observed or currency!='KRW') and currency_of(observed)!=currency:
            raise ValueError('source currency mismatch')
        if not t.grid:raise ValueError('empty table')
        for k in t.cells:
            f=cells.pop((t.id,k),None)
            if f and currency!='KRW' and observed!=f['unit']:
                raise ValueError('source unit mismatch')
            if f and (f['raw']!=t.cells[k] or f['context']!=t.meta[k].get('ACONTEXT','') or
                      value(t.cells[k])*f['scale']!=f['amount']):
                raise ValueError('source cell mismatch')
    if cells or gap!=row['gap']:raise ValueError('incomplete handoff')
    return parts,gap


def worker(job):
    from etf_tag_scan import scan
    if not (re.fullmatch('[0-9A-Za-z]{6}',job['stock']) and
            (not job['receipt'] or re.fullmatch('[0-9]{14}',job['receipt']))):
        raise ValueError('invalid DART path')
    return plan(scan(job))


def etf_routes():
    proc=subprocess.run([sys.executable,'-X','utf8',str(Path(__file__).resolve()),'--queue'],
                        cwd=HERE,stdout=subprocess.PIPE,check=True)
    return json.loads(proc.stdout)


def etf_candidates(r):
    from stage1 import candidate_packet
    st=dict(scope=r['scope'],TQA=r['total'])
    if r.get('precision') or r.get('total_source'):
        st['precision']=total_scale(r)
    if r.get('currency','KRW')!='KRW':st['currency']=r['currency']
    return candidate_packet('ETF',r['code'],r['company'],r['receipt'],r['filing_sha'],
                            st)


def etf_packet(r):
    """Defer the full candidate scan for reconciled filings until OTHER."""
    from detail_pilot import original_bytes
    from choose_filing_table import sections
    if r['route']=='stage1' and (r.get('total') or 0)>0:
        packet=etf_candidates(r)
        packet.update(revenue=dict(r,candidate_tables=[]),tags=dict(detail_checks=[]))
        return packet
    xml=original_bytes(r).decode('utf-8-sig')
    _,overview=sections(xml)
    if r['route']=='stage1':
        r=dict(r,candidate_tables=[])
    payload=dict(code=r['code'],company=r['company'],receipt=r['receipt'],scope=r['scope'],
                 period='CFY2026dTQA',total_won=r['total'],overview=overview,
                 options=[],amount_options=[],tables={})
    return dict(market='ETF',sha=r['filing_sha'],payload=payload,revenue=r,tags=dict(detail_checks=[]))


if __name__=='__main__':
    from etf_tag_scan import jobs,OUT,PERIOD,ProcessPoolExecutor
    from discontinued_scan import encode,write_once
    if sys.argv[1:] in (['--etf'],['--queue']):
        from reporting_routes import population,route
        by_code={a['종목코드']:a for a in population() if a['ETF']=='Y'}
        roster=jobs()
        if set(by_code)!={j['stock'] for j in roster}:raise ValueError('ETF cohort mismatch')
        with ProcessPoolExecutor(8) as pool:rows=list(pool.map(route,[by_code[j['stock']] for j in roster]))
        if '--queue' in sys.argv:
            json.dump(rows,sys.stdout,ensure_ascii=False)
            sys.exit()
        cfg=dict(period=PERIOD,source='DART main XML',retries=0,model_calls=0,
                 rule='half display unit per source cell',scripts={n:sha256((HERE/(n+'.py')).read_bytes()).hexdigest()
                 for n in ('revenue_route','etf_tag_scan','etf_tag_report','etf_tag_tables',
                           'discontinued_scan','discontinued_review','random30','batch33_detail')})
        dest=OUT/'routing'
        dest.mkdir(exist_ok=True)
        for route in ('stage1','stage2','finance','unavailable'):
            selected=[r for r in rows if r['route']==route]
            data=encode(dict(config=cfg,rows=selected))
            print(len(selected),write_once(dest/(route+'-'+sha256(data).hexdigest()+'.json'),data))
    else:
        json.dump([worker(j) for j in json.load(sys.stdin)],sys.stdout,ensure_ascii=False)
