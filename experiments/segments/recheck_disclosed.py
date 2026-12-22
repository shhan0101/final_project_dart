"""Replay only saved DART detail responses. Never query a model or evaluation source."""
import sys
import selection_trial50 as trial
if __name__=='__main__':
    sys.addaudithook(trial.guard)
import json
from collections import Counter
from hashlib import sha256
from batch33_start import folder,read,one,save
from detail_pilot import filing,original_bytes,validate_detail,select_detail,reconcile
from freeze_display33 import projections
from disclosed_report import report


def recheck(x,packet,dest):
    assert x['code']==packet['payload']['code'] and x['filing_sha']==packet['sha']
    assert x['final_raw'] in original_bytes(x).decode('utf-8-sig')
    if x['level']!='SEGMENT':
        p=packet['payload']
        opts=[o for o in p['options'] if o['table']==x['final_table']]
        if opts and all('rows' in o for o in opts):
            x['projection']=projections(x['final_raw'],opts,x['total'])
        return
    tabs=filing(x)
    calls=iter(read(dest/'calls'/c['file']) for c in x['calls'] if c['role']=='detail')
    results=[]
    for old in x['details']:
        parent=old['parent']
        attempts=[]
        for prior in old['attempts']:
            if not prior['sent']:
                attempts.append(prior)
                continue
            call=next(calls)
            data=call['input']
            assert call['status']=='completed' and data['parent']==parent
            assert [v['table'] for v in data['candidates']]==prior['sent']
            result={k:prior[k] for k in ('parent','hits','sent','amount_hits') if k in prior}
            result.update(status='미확보',children=[],unallocated=parent['krw'])
            attempts.append(validate_detail(parent,tabs,data['candidates'],result,json.loads(call['output'])))
        if old.get('retry_error'):
            call=next(calls)
            assert call['input']['parent']==parent and call['status']!='completed'
            attempts[0]['retry_error']=old['retry_error']
        assert 1<=len(attempts)<=2
        results.append(dict(select_detail(attempts),before_status=old['status']))
    assert next(calls,None) is None
    reconcile(results)
    x['details']=results


def main():
    dest=folder()
    source=dest/'config-93d4023292de654c53115409a577c011830e934e3b30780111acaebdc69d35ac'/'frozen-957497dfc744dbf1f5fb4dc22ea53c1433bc11c338ded6e953929d6e14207c91.json'
    old=read(source)
    packets=one(dest,'packets')
    rows=old['results']
    assert len(rows)==33 and len({r['code'] for r in rows})==33
    for x,p in zip(rows,packets,strict=True):
        recheck(x,p,dest)
    config=read(dest/old['settings'])
    config.update(replay_source=source.name,new_calls=0,inputs='DART XML + recorded DART responses',
                  policy='full then partial, source cells only, at most one recorded retry')
    for name in ('detail_pilot','recheck_disclosed','freeze_display33','disclosed_report'):
        config['scripts'][name]=sha256((trial.HERE/(name+'.py')).read_bytes()).hexdigest()
    settings=save(dest,'recheck',config)
    path=save(settings.with_suffix(''),'frozen',dict(settings=settings.name,results=rows))
    print(path)
    print(Counter((d['before_status'],d['status']) for x in rows for d in x['details']))
    report(path.parent,packets,rows)


if __name__=='__main__':
    main()
