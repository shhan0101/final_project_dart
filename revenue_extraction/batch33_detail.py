"""Default CJ flow for the fixed 33. Stage 1 is produced by batch33_start."""
import sys
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
from batch33_start import folder,one,read
from detail_pilot import (MODEL,prepare,save,original_bytes,clean,mask,PROMPT,ROUTE,PICK,PARENT,DETAIL,
                          enum,obj,reselect,filing,parent_rows,expand,reconcile,SCALES)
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
from pathlib import Path
from hashlib import sha256
import json,re
from product_recovery import recover_product, PRODUCT_PICK, PRODUCT_CELLS
import detail_mcp

FORCED = re.sub(r'   OTHER — .*\n', '', PROMPT).replace(
    '제품군별 매출이 없으면 다음 두 유형 중 하나를 선택하십시오.',
    '제품군별 매출이 없으면 아래 유형을 검토하십시오.') + """
마지막 후보입니다. SEGMENT, PRODUCT, SEGMENT_PRODUCT 중 표의 구조에 가장 가까운 하나를 반드시 선택하십시오."""

def digest(data):
    return sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def classify_verified(row,packet,xml,ask):
    """Classify the selected source before extracting any new segment cells."""
    p=packet['payload']
    info={'기업 정보':[row['company'],row['code'],row['scope'],'2026년 9월 누적'],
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


def main():
    dest=folder()
    cohort=one(dest,'cohort')
    stage=one(dest,'reviewed')
    packets=one(dest,'packets')
    assert [r['code'] for r in stage['results']]==[j['code'] for j in cohort['cohort']]
    assert len(packets)==len(cohort['cohort'])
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
                  ('pipeline_paths','batch33_start','batch33_detail','random30','segment_gate','detail_pilot',
                   'segment_basis','classify33','tagged_segments','stage1',
                   'product_recovery','freeze_display33','detail_limits','detail_mcp','dart_section_mcp')}))
    out=settings.with_suffix('')
    if trial.LIVE:
        from openai import OpenAI
        client=OpenAI(api_key=trial.pipeline_api_key(),timeout=180,max_retries=0)
    def process(pair):
        row,p=pair
        from revenue_route import reporting_prompt
        reporting=p.get('revenue') or {}
        code=row['code']
        calls=[]
        lookup=detail_mcp.DetailLookup(row,live=trial.LIVE,mode=mode)
        def ask(prompt,payload,schema):
            if row.get('currency','KRW')!='KRW':
                payload=dict(payload,currency=row['currency'],
                             금액기준='krw 이름의 필드도 공시 통화 기준 금액이다. 다른 통화의 금액은 제외한다.')
            role=next(k for k,v in prompts.items() if v==prompt)
            prompt=reporting_prompt(prompt,reporting)
            if role=='detail':
                payload=lookup.selection_input(payload)
            return json.loads(request(role,prompt,payload,schema)['output'])

        def request(role,prompt,payload,schema,tools=None):
            inputs=[MODEL,prompt,payload,schema]
            if role in ('detail_affiliation','detail_after_mcp'):
                inputs.extend([row['filing_sha'],tools])
            key=digest(inputs)
            files=list((dest/'calls').glob(key+'-*.json'))
            if files:
                f,=files
                rec=read(f)
            elif trial.LIVE:
                opts=dict(tools=tools,tool_choice='auto',parallel_tool_calls=False) if tools else {}
                resp=client.responses.create(model=MODEL,store=False,instructions=prompt,**opts,
                    input=json.dumps(payload,ensure_ascii=False),max_output_tokens=2600,
                    text={'format':dict(type='json_schema',name='decision',strict=True,schema=schema)})
                rec=dict(role=role,key=key,input=payload,output=resp.output_text,status=resp.status,
                         usage=resp.usage.model_dump())
                if tools:
                    rec['tool_calls']=[dict(name=v.name,call_id=v.call_id,arguments=v.arguments)
                                       for v in resp.output if v.type=='function_call']
                f=save(dest/'calls',key,rec)
            else:
                raise RuntimeError('missing response '+role)
            if rec['key']!=key:
                raise ValueError('response mismatch')
            call=dict(role=role,file=f.name,usage=rec['usage'])
            if rec.get('tool_calls'):
                call['mcp_tools']=[v['name'] for v in rec['tool_calls']]
            if '추가공시' in payload:
                call['evidence_chars']={str(v['section']):len(v['text']) for v in payload['추가공시']}
            calls.append(call)
            if rec['status']!='completed':
                raise ValueError('incomplete '+role)
            return rec
        x=dict(**{k:row[k] for k in ('code','company','scope','receipt','filing_sha','total','status','table','raw','checked')},
               first_calls=row['calls'],calls=calls,details=[],errors=[],trace=[],parents=[],basis={},affiliate={},
               initial='ERROR',level='ERROR',final_table=row['table'],final_raw=row['raw'])
        def error(role,e):
            x['errors'].append([role,type(e).__name__,str(e)[:160] if isinstance(e,(ValueError,KeyError)) else ''])
        try:
            xml=original_bytes(row).decode('utf-8-sig')
            routed=cohort.get('revenue_route')
            direct=bool(routed and row['route']=='stage2')
            if routed:
                # Use the same frozen statement precision for both extraction paths.
                x['precision']=total_scale(reporting)
                row=dict(row,precision=x['precision'])
                x.update(discontinued=row['discontinued'],route=row['route'],currency=p['revenue']['currency'])
                if reporting.get('total_source',{}).get('operating_check'):
                    x['operating_revenue']=True
                    x['total_source']=reporting['total_source']
                if row['next_step']!='detail':
                    x.update(initial='REVIEW',level='REVIEW',reason=row['reason'])
                    x['unverified_parents']=row.get('unverified_parents',[])
                    save(out,code,x)
                    return x
                x.update(detail_checks=p['tags']['detail_checks'])
                if direct:
                    parts,gap=check_handoff(row,p,xml)
                    x.update(parents=parts,gap=gap)
                else:
                    check_identity(row,p['revenue'])
                    x['checked']=False
            else:
                public,private=prepare(p)
                tid,raw,items=private[row['number']]
                assert tid==row['table'] and raw==row['raw'] and code==p['payload']['code']
            tagged=row.get('tagged')
            if not routed and tagged:
                if p['tags']['candidates'] != [tagged] or tid != tagged['table']:
                    raise ValueError('tagged packet mismatch')
                x['tagged']=tagged
                x['detail_checks']=p['tags']['detail_checks']
            verified=bool(routed or tagged)
            if verified:
                x.update(classify_verified(row,p,xml,ask))
                if x['initial']=='OTHER' and not x.get('retained_original'):
                    # Never attach the original segment amounts to a replacement table.
                    if direct:
                        x.update(original_parents=parts,original_gap=gap,parents=[],gap=None)
                    x['checked']=False
                    if x['level']=='OTHER':
                        x['reason']='대체 매출표 미확보'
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
            if routed and x['level'] in ('PRODUCT','SEGMENT_PRODUCT'):
                x['product_checked']=False
                try:
                    recover_product(x,p,xml,ask)
                except Exception as e:
                    error('product',e)
                    x.update(level='REVIEW',reason='제품 매출 검산 미완료')
            if x['level']=='SEGMENT':
                tabs=filing(row)
                t=tabs.get(int(x['final_table'][1:]))
                if t is None or t.id!=x['final_table'] or t.raw!=x['final_raw']:
                    raise ValueError('사업부표 원문 범위 확인 필요')
                if (routed and not direct) or (verified and x['initial']=='OTHER' and not x.get('retained_original')):
                    parts,gap=parent_rows(dict(row,raw=t.raw),t,ask)
                    x['checked']=True
                elif not routed and tagged:
                    parts,gap=tagged_parents(t,tagged,row['scope'],row['total'])
                elif not routed:
                    parts,gap=parent_rows(dict(row,raw=t.raw),t,ask)
                state=basis_search(parts,tabs,row['total'],total_scale(row))
                x.update(parents=parts,gap=gap,basis=state)
                overview=p['payload']['overview']
                def decide(payload,schema):
                    return lookup.review(request,payload,schema)
                def verify(table,candidate,items,parent,target,audit):
                    return check_affiliation(table,candidate,items,parent,parts,overview,target,audit,decide)
                for parent in parts:
                    if parent['adjustment'] or parent['krw']<=0:
                        continue
                    try:
                        expand_fn=expand_disclosed if cohort.get('retry_other_percent')==30 else expand
                        x['details'].append(expand_fn(parent,tabs,overview,ask,
                            state['segments'][parent['value']],verify=verify))
                    except Exception as e:
                        error('detail '+parent['name'],e)
                reconcile(x['details'])
        except Exception as e:
            error('stage2',e)
        print(code,x['initial'],x['level'],len(calls),x['errors'],flush=True)
        if routed and row.get('discontinued',{}).get('filing_sha'):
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
