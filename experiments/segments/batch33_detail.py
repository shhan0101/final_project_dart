"""Default CJ flow for the fixed 33. Stage 1 is produced by batch33_start."""
import sys
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
from batch33_start import folder,one,read
from detail_pilot import (MODEL,prepare,save,original_bytes,clean,mask,PROMPT,ROUTE,PICK,PARENT,DETAIL,
                          enum,array,obj,STR,reselect,filing,parent_rows,expand,reconcile,SCALES)
from segment_basis import basis_search
from tagged_segments import tagged_parents
from revenue_route import check_handoff,check_identity,etf_candidates
from revenue_text_search import source as amount_source
from detail_pilot import MAX_OTHER,expand_disclosed
from all_table_candidates import TABLES
from choose_filing_table import sections
from table_only_preview import render
import external_pilot as ext
import subsegment_pilot as sub
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256
import json,re
from product_recovery import recover_product, PRODUCT_PICK, PRODUCT_CELLS

FORCED = re.sub(r'   OTHER — .*\n', '', PROMPT).replace(
    '제품군별 매출이 없으면 다음 두 유형 중 하나를 선택하십시오.',
    '제품군별 매출이 없으면 아래 유형을 검토하십시오.') + """
마지막 후보입니다. SEGMENT, PRODUCT, SEGMENT_PRODUCT 중 표의 구조에 가장 가까운 하나를 반드시 선택하십시오."""

def digest(data):
    return sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def verify_basis(state,parts,tabs,row,ask):
    parents={f'S{i}':p for i,p in enumerate(parts,1) if not p['adjustment']}
    groups=ext.collect(tabs,row,list(parents.values()))
    state['candidate_tables']={k:[v['table'] for v in group] for k,group in groups.items()}
    if not groups['4'] or not groups['2'] or row['scope']!='연결':
        return
    issue=''
    for limit in [3,None]:
        view={k:g[:limit] for k,g in groups.items()}
        data=dict(company=row['company'],scope=row['scope'],company_krw=row['total'],
                  anchor=tabs[int(row['table'][1:])].grid,parents=parents,groups=view,previous_issue=issue)
        schema=obj(decisions=array(id=enum(parents),bridge=enum(['none',*ext.refs(view,'4')]),
                    corroboration=enum(['none',*ext.refs(view,'2')]),reason=STR))
        answer=ask(ext.PROMPT,data,schema)
        try:
            verified=ext.check(answer,tabs,dict(row,parents=parts),parents,view)
        except (ValueError,KeyError,IndexError) as e:
            issue=str(e)
            if all(len(g)<=3 for g in groups.values()):
                break
            continue
        state['crosscheck']=verified
        for x in verified['rows']:
            info=state['segments'][parents[x['id']]['value']]
            for field,ref,k in [('internal','internal_ref','signed_internal'),('external','bridge','external')]:
                table,cell=x[ref].split(':')
                info[field]=dict(krw=x[k],cell=cell,table=table)
        state['status']='verified'
        return
    state['crosscheck_issue']=issue

def affiliates(xml,tabs,parts,state,row,ask):
    rel,groups=sub.collect(xml,tabs)
    if not groups:
        return dict(rows=[],tables=[])
    parents=[]
    for i,p in enumerate(parts,1):
        if p['adjustment']:
            continue
        b=state['segments'][p['value']]
        parents.append(dict(id=f'S{i}',name=p['name'],source=p['krw'],
            internal=b['internal'] and b['internal']['krw'],external=b['external'] and b['external']['krw']))
    refs={x['ref']:x for g in groups.values() for x in g['rows']}
    if not refs:
        return dict(rows=[],tables=[])
    data=dict(company=row['company'],period='2026년 1~9월',scope=row['scope'],parents_krw=parents,
              relations=rel,candidates=groups)
    schema=obj(decisions=array(ref=enum(refs),segment=enum([p['id'] for p in parents]+['unknown']),
                    role=enum(['main','alternate','overlap','adjustment','exclude'])),summary=STR)
    a=ask(sub.PROMPT,data,schema)
    if sorted(d['ref'] for d in a['decisions'])!=sorted(refs):
        raise ValueError('missing or duplicate subsidiary row')
    out=[]
    names={p['id']:p['name'] for p in parents}
    for d in a['decisions']:
        g=groups[d['ref'].split(':')[0]]
        item=refs[d['ref']]
        out.append(dict(**d,parent=names.get(d['segment'],'귀속 미확인'),owner=g['owner'],label=item['label'],
                   krw=item['amount']*SCALES[g['unit']],group_external=None))
    return dict(rows=out,tables=list(groups),summary=a['summary'])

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
             'external':ext.PROMPT,'affiliate':sub.PROMPT,'forced':FORCED,
             'product_pick':PRODUCT_PICK,'product_cells':PRODUCT_CELLS}
    extra={}
    if cohort.get('revenue_route'):
        extra['route_script']=sha256((trial.HERE/'revenue_route.py').read_bytes()).hexdigest()
    settings=save(dest,'config',dict(cohort=cohort,prompts=prompts,stage1=digest(stage),**extra,
         scripts={n:sha256((trial.HERE/(n+'.py')).read_bytes()).hexdigest() for n in
                  ('pipeline_paths','batch33_start','batch33_detail','random30','segment_gate','detail_pilot','external_pilot',
                   'subsegment_pilot','segment_basis','classify33','tagged_segments','stage1',
                   'product_recovery','freeze_display33','detail_limits')}))
    out=settings.with_suffix('')
    if trial.LIVE:
        from dotenv import dotenv_values
        from openai import OpenAI
        client=OpenAI(api_key=dotenv_values(trial.HERE.parents[1]/'.env')['OPENAI_API_KEY'],timeout=180,max_retries=0)
    def process(pair):
        row,p=pair
        from revenue_route import reporting_prompt
        reporting=p.get('revenue') or {}
        code=row['code']
        calls=[]
        def ask(prompt,payload,schema):
            if row.get('currency','KRW')!='KRW':
                payload=dict(payload,currency=row['currency'],
                             금액기준='krw 이름의 필드도 공시 통화 기준 금액이다. 다른 통화의 금액은 제외한다.')
            role=next(k for k,v in prompts.items() if v==prompt)
            prompt=reporting_prompt(prompt,reporting)
            key=digest([MODEL,prompt,payload,schema])
            files=list((dest/'calls').glob(key+'-*.json'))
            if files:
                f,=files
                rec=read(f)
            elif trial.LIVE:
                resp=client.responses.create(model=MODEL,store=False,instructions=prompt,
                    input=json.dumps(payload,ensure_ascii=False),max_output_tokens=7000 if role=='affiliate' else 2600,
                    text={'format':dict(type='json_schema',name='decision',strict=True,schema=schema)})
                rec=dict(role=role,key=key,input=payload,output=resp.output_text,status=resp.status,
                         usage=resp.usage.model_dump())
                f=save(dest/'calls',key,rec)
            else:
                raise RuntimeError('missing response '+role)
            if rec['key']!=key:
                raise ValueError('response mismatch')
            calls.append(dict(role=role,file=f.name,usage=rec['usage']))
            if rec['status']!='completed':
                raise ValueError('incomplete '+role)
            return json.loads(rec['output'])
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
                state=basis_search(parts,tabs,row['total'])
                x.update(parents=parts,gap=gap,basis=state)
                try:
                    verify_basis(state,parts,tabs,dict(row,table=t.id),ask)
                except Exception as e:
                    error('external',e)
                for parent in parts:
                    if parent['adjustment'] or parent['krw']<=0:
                        continue
                    try:
                        expand_fn=expand_disclosed if cohort.get('retry_other_percent')==30 else expand
                        x['details'].append(expand_fn(parent,tabs,p['payload']['overview'],ask,state['segments'][parent['value']]))
                    except Exception as e:
                        error('detail '+parent['name'],e)
                reconcile(x['details'])
                try:
                    x['affiliate']=affiliates(xml,tabs,parts,state,row,ask)
                except Exception as e:
                    error('affiliate',e)
        except Exception as e:
            error('stage2',e)
        print(code,x['initial'],x['level'],len(calls),len(x['affiliate'].get('rows',[])),x['errors'],flush=True)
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
