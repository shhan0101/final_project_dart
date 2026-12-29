"""Stage two. One independent graph invocation per company."""
from report_period import ACTIVE as PERIOD_SPEC
import sys
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
from batch33_start import folder,one
from detail_pilot import (MODEL,prepare,save,original_bytes,clean,mask,PROMPT,ROUTE,PICK,PARENT,DETAIL,
                          enum,obj,reselect,filing,parent_rows,expand,reconcile)
from segment_basis import basis_search
from detail_limits import total_scale
from tagged_segments import tagged_parents
from revenue_route import check_handoff,check_identity,etf_candidates
from revenue_text_search import source as amount_source
from detail_pilot import MAX_OTHER,expand_disclosed,check_affiliation
from all_table_candidates import TABLES
from choose_filing_table import sections
from table_only_preview import render
from concurrent.futures import ThreadPoolExecutor
from typing import TypedDict, Callable
from langgraph.graph import StateGraph, START, END
from langsmith import tracing_context
from stage2_calls import bind_calls, digest
from hashlib import sha256
import re
from product_recovery import recover_product, PRODUCT_PICK, PRODUCT_CELLS
import detail_mcp

FORCED = re.sub(r'   OTHER — .*\n', '', PROMPT).replace(
    '제품군별 매출이 없으면 다음 두 유형 중 하나를 선택하십시오.',
    '제품군별 매출이 없으면 아래 유형을 검토하십시오.') + """
마지막 후보입니다. SEGMENT, PRODUCT, SEGMENT_PRODUCT 중 표의 구조에 가장 가까운 하나를 반드시 선택하십시오."""

def classify_verified(row,packet,xml,ask):
    """Classify the selected source before extracting any new segment cells."""
    p=packet['payload']
    info={'기업 정보':[row['company'],row['code'],row['scope'],PERIOD_SPEC.title],
          '사업의 개요':mask(p['overview'])}
    marks,_=sections(xml)
    def preview(start,raw):
        heading=next((s[3] for s in reversed(marks) if s[0]<=start),'')
        return {'목차':heading,'행':render(raw)}

    def classify(start,view,force=False):
        before=xml[max(0,start-2500):start].rsplit('</TABLE>',1)[-1]
        titles=re.findall(r'<(?:P|TITLE)\b[^>]*>(.*?)</(?:P|TITLE)>',before,re.S)
        context=mask(' '.join(clean(s) for s in titles)[-220:])
        payload={**info,'목차':view['목차'],'표 직전 문구':context,'표':view['행']}
        allowed=[v for v in ROUTE if not force or v!='OTHER']
        level=ask(FORCED if force else PROMPT,payload,obj(level=enum(allowed)))['level']
        if level not in allowed:
            raise ValueError('invalid table classification')
        return level

    item=next((o for o in p['amount_options'] if o['table']==row['table']),None)
    if row.get('route')=='stage1' and item and 'start' in item:
        offset,original=item['start'],amount_source(xml,item)
    else:
        source=next((m for i,m in enumerate(TABLES.finditer(xml),1) if f'T{i}'==row['table']),None)
        if source is None:
            raise ValueError('verified source table mismatch')
        offset,original=source.start(),source[0]
    if original!=row['raw']:
        raise ValueError('verified source table mismatch')
    if row.get('route')=='stage2' and packet['revenue'].get('finance_basis')=='segment_note':
        return dict(initial='SEGMENT',level='SEGMENT',trace=[],final_table=row['table'],final_raw=original)
    level=classify(offset,preview(offset,original))
    result=dict(initial=level,level=level,trace=[],final_table=row['table'],final_raw=original)
    if level!='OTHER':
        return result

    revenue=packet.get('revenue') or row
    if revenue.get('route')=='stage2' and not (p['options'] or p['amount_options']):
        p=etf_candidates(revenue)['payload']
    candidates={}
    for item in p['options']+p['amount_options']:
        candidates.setdefault(item['table'],item)
    if revenue.get('route')=='stage1':
        for tid in revenue.get('candidate_tables',[]):
            candidates.setdefault(tid,{})
    matches={f'T{i}':m for i,m in enumerate(TABLES.finditer(xml),1)}
    remaining={}
    for tid,item in candidates.items():
        if tid==row['table']:
            continue
        if 'start' in item:
            start,raw=item['start'],amount_source(xml,item)
        else:
            start,raw=matches[tid].start(),matches[tid][0]
        if raw==original:
            continue
        n=int(tid[1:]) if tid.startswith('T') else len(matches)+1+len(remaining)
        remaining[n]=(tid,start,raw,preview(start,raw))
    if not remaining:
        result.update(retained_original=True,forced_classification=True,forced_table=row['table'])
        result['level']=classify(offset,preview(offset,original),True)
        return result
    while remaining and len(result['trace'])<MAX_OTHER:
        tables=[dict(v,번호=i) for i,(_,_,_,v) in remaining.items()]
        n=ask(PICK,dict(info,표=tables),obj(number=enum(remaining,'integer')))['number']
        tid,start,raw,view=remaining.pop(n)
        force=not remaining or len(result['trace'])+1==MAX_OTHER
        level=classify(start,view,force)
        if force:
            result.update(forced_classification=True,forced_table=tid)
        result['trace'].append(dict(number=n,table=tid,level=level))
        if level!='OTHER':
            result.update(level=level,final_table=tid,final_raw=raw)
            break
    return result



class State(TypedDict, total=False):
    row: dict
    packet: dict
    result: dict
    routed: bool
    retry: bool
    ask: Callable
    review: Callable
    xml: str
    tables: dict


def handoff(s: State):
    row, packet, x = s['row'], s['packet'], s['result']
    xml = original_bytes(row).decode('utf-8-sig')
    if s['routed']:
        reporting = packet['revenue']
        x.update(precision=total_scale(reporting), discontinued=row['discontinued'],
                 route=row['route'], currency=reporting['currency'])
        row = dict(row, precision=x['precision'])
        if reporting.get('total_source', {}).get('operating_check'):
            x.update(operating_revenue=True, total_source=reporting['total_source'])
        if row['next_step'] != 'detail':
            x.update(initial='REVIEW', level='REVIEW', reason=row['reason'],
                     unverified_parents=row.get('unverified_parents', []))
            return {'result': x}
        x['detail_checks'] = packet['tags']['detail_checks']
        if row['route'] == 'stage2':
            parts, gap = check_handoff(row, packet, xml)
            x.update(parents=parts, gap=gap)
        else:
            check_identity(row, reporting)
            x['checked'] = False
    return dict(row=row, xml=xml, result=x)


def classify(s: State):
    row, p, x, xml, ask = s['row'], s['packet'], s['result'], s['xml'], s['ask']
    if not s['routed']:
        public, private = prepare(p)
        tid, raw, items = private[row['number']]
        if (tid, raw, p['payload']['code']) != (row['table'], row['raw'], row['code']):
            raise ValueError('original table mismatch')
        if row.get('tagged'):
            if p['tags']['candidates'] != [row['tagged']] or tid != row['tagged']['table']:
                raise ValueError('tagged packet mismatch')
            x.update(tagged=row['tagged'], detail_checks=p['tags']['detail_checks'])
    if s['routed'] or row.get('tagged'):
        x.update(classify_verified(row, p, xml, ask))
        if replaced(x):
            if s['routed'] and row['route'] == 'stage2':
                x.update(original_parents=x['parents'], original_gap=x['gap'], parents=[], gap=None)
            x['checked'] = False
            if x['level'] == 'OTHER':
                x['reason'] = '대체 매출표 미확보'
    else:
        start=xml.index(raw)
        context=xml[max(0,start-2500):start].rsplit('</TABLE>',1)[-1]
        titles=[clean(t) for t in re.findall(r'<(?:P|TITLE)\b[^>]*>(.*?)</(?:P|TITLE)>',context,re.S)]
        public['목차']=p['payload']['tables'].get(tid,items[0])['heading']
        public['표 직전 문구']=mask(' '.join(t for t in titles if t)[-220:])
        public['표']=public.pop('표')[row['number']-1]['행']
        x['initial']=x['level']=ask(PROMPT,public,obj(level=enum(ROUTE)))['level']
        if x['initial']=='OTHER':
            q=reselect(row,p,ask)
            x.update(trace=q['trace'],level=q['level'],final_table=q['final_table'],final_raw=q['raw'])
    return dict(result=x)


def replaced(x):
    return x['initial'] == 'OTHER' and not x.get('retained_original')


def branch(s: State):
    level = s['result']['level']
    if level == 'SEGMENT':
        return 'segments'
    if s['routed'] and level in ('PRODUCT', 'SEGMENT_PRODUCT'):
        return 'products'
    return END


def record_error(x, role, exc):
    message = str(exc)[:160] if isinstance(exc, (ValueError, KeyError)) else ''
    x['errors'].append([role, type(exc).__name__, message])


def products(s: State):
    x = s['result']
    x['product_checked'] = False
    try:
        recover_product(x, s['packet'], s['xml'], s['ask'])
    except Exception as exc:
        record_error(x, 'product', exc)
        x.update(level='REVIEW', reason='제품 매출 검산 미완료')
    return dict(result=x)


def segments(s: State):
    row, x = s['row'], s['result']
    tables = filing(row)
    table = tables.get(int(x['final_table'][1:]))
    if table is None or table.id != x['final_table'] or table.raw != x['final_raw']:
        raise ValueError('사업부표 원문 범위 확인 필요')
    if s['routed'] and row['route'] == 'stage2' and not replaced(x):
        parts, gap = x['parents'], x['gap']
    elif not s['routed'] and row.get('tagged') and not replaced(x):
        parts, gap = tagged_parents(table, row['tagged'], row['scope'], row['total'])
    else:
        parts, gap = parent_rows(dict(row, raw=table.raw), table, s['ask'])
        if s['routed'] or row.get('tagged'):
            x['checked'] = True
    basis = basis_search(parts, tables, row['total'], total_scale(row))
    x.update(parents=parts, gap=gap, basis=basis)
    return dict(result=x, tables=tables)


def details(s: State):
    x = s['result']
    overview = s['packet']['payload']['overview']
    expand_fn = expand_disclosed if s['retry'] else expand

    def verify(table, candidate, items, parent, target, audit):
        return check_affiliation(table, candidate, items, parent, x['parents'],
                                 overview, target, audit, s['review'])

    for parent in x['parents']:
        if parent['adjustment'] or parent['krw'] <= 0:
            continue
        try:
            basis = x['basis']['segments'][parent['value']]
            x['details'].append(expand_fn(parent, s['tables'], overview, s['ask'], basis, verify=verify))
        except Exception as exc:
            record_error(x, 'detail ' + parent['name'], exc)
    return dict(result=x)


def reconcile_details(s: State):
    reconcile(s['result']['details'])
    return dict(result=s['result'])


def build_graph():
    graph = StateGraph(State)
    for node in (handoff, classify, products, segments, details, reconcile_details):
        graph.add_node(node.__name__, node)
    graph.add_edge(START, 'handoff')
    graph.add_conditional_edges('handoff', lambda s: END if s['result']['level'] == 'REVIEW' else 'classify',
                                [END, 'classify'])
    graph.add_conditional_edges('classify', branch, ['segments', 'products', END])
    graph.add_edge('products', END)
    graph.add_edge('segments', 'details')
    graph.add_edge('details', 'reconcile_details')
    graph.add_edge('reconcile_details', END)
    return graph.compile()


def main(reuse=None):
    dest=folder()
    cohort=one(dest,'cohort')
    stage=one(dest,'reviewed')
    packets=one(dest,'packets')
    codes = [j['code'] for j in cohort['cohort']]
    if [r['code'] for r in stage['results']] != codes or len(packets) != len(codes):
        raise ValueError('stage two cohort mismatch')
    prompts={'classify':PROMPT,'repick':PICK,'parent':PARENT,'detail':DETAIL,
             'forced':FORCED,
             'product_pick':PRODUCT_PICK,'product_cells':PRODUCT_CELLS}
    mode = detail_mcp.input_mode(cohort)
    full134 = mode == 'full134'
    extra=dict(detail_mcp=dict(tools=[] if full134 else detail_mcp.TOOLS,guide=detail_mcp.GUIDE,
                              verify=detail_mcp.VERIFY,mode=mode,
                              option="" if full134 else detail_mcp.OPTION,rounds_per_segment=0 if full134 else 1,
                              sections=[3,4],content="full"))
    if cohort.get('revenue_route'):
        extra['route_script']=sha256((trial.HERE/'revenue_route.py').read_bytes()).hexdigest()
    settings=save(dest,'config',dict(cohort=cohort,prompts=prompts,stage1=digest(stage),**extra,
         scripts={n:sha256((trial.HERE/(n+'.py')).read_bytes()).hexdigest() for n in
                  ('pipeline_paths','report_period','batch33_start','batch33_detail','stage2_calls','random30','extraction_llm','segment_gate','detail_pilot',
                   'segment_basis','classify33','tagged_segments','stage1',
                   'product_recovery','freeze_display33','detail_limits','detail_mcp','dart_section_mcp')}))
    out=settings.with_suffix('')
    client=None
    if trial.LIVE:
        from extraction_llm import extraction_model
        client=extraction_model(MODEL,trial.pipeline_api_key(),180)
    graph=build_graph()

    def process(pair):
        row,p=pair
        code, calls = row['code'], []
        if reuse and code in reuse:
            x = reuse[code]
            if any(row[k]!=x[k] for k in ('code','receipt','filing_sha','scope','total')):
                raise ValueError('recovery input mismatch')
            save(out,code,x)
            return x
        ask, review = bind_calls(row, p, cohort, mode, prompts, dest, client, calls)
        x=dict(**{k:row[k] for k in ('code','company','scope','receipt','filing_sha','total','status','table','raw','checked')},
               first_calls=row['calls'],calls=calls,details=[],errors=[],trace=[],parents=[],basis={},affiliate={},
               initial='ERROR',level='ERROR',final_table=row['table'],final_raw=row['raw'])
        state = State(row=row, packet=p, result=x, ask=ask, review=review,
                      routed=bool(cohort.get('revenue_route')), retry=cohort.get('retry_other_percent') == 30)
        try:
            with tracing_context(enabled=False):
                x = graph.invoke(state)['result']
        except Exception as exc:
            record_error(x, 'stage2', exc)
        print(code,x['initial'],x['level'],len(calls),x['errors'],flush=True)
        if (cohort.get('revenue_route') and row.get('next_step') == 'detail'
                and row.get('discontinued', {}).get('filing_sha')):
            ledger=x.get('product_cells',[]) if x.get('product_checked') else x['parents']
            x['final_discontinued_adjustments']=[
                p['discontinued_adjustment'] for p in ledger if p.get('discontinued_adjustment')]
        save(out,code,x)
        return x
    with ThreadPoolExecutor(5) as pool:
        results=list(pool.map(process,zip(stage['results'],packets,strict=True)))
    print(save(out,'frozen',dict(settings=settings.name,results=results)),flush=True)
    if cohort.get('fresh33'):
        from disclosed_report import report
        report(dest,packets,results)

if __name__=='__main__':
    main()
