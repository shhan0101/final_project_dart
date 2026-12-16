from pair_tree import *
from copy import deepcopy
def regression():
    s=run_tree(pair[0]);n=run_tree(pair[1])
    assert s['audit']['unmapped'][0]['ref']=='T28:R5C3'
    assert s['audit']['replaced']['delta']==147172000000
    assert n['audit']['mixed']==['I1'] and n['audit']['replaced']['delta']==87634000
    assert not compare(105,100)['within5']
    for op in ['duplicate','parent','subtotal','missing','total','ir']:
        t=deepcopy(n if op=='ir' else s)
        rows=t['decision']['assignments']
        if op=='duplicate':rows.append(rows[0])
        if op=='missing':rows.pop()
        if op=='parent':next(r for r in rows if r['ref']=='T28:R5C3')['parent']=2
        if op=='subtotal':t['context']['leaves']['T28:R2C3']['won']+=1
        if op=='total':t['context']['company_won']+=1
        if op=='ir':t['context']['leaves']['I1']['parent']='wrong'
        try:audit(t)
        except ValueError as e: print(op,'blocked',str(e)[:70])
        else:raise AssertionError(op)
    assert not s['resolved']['review']
    assert n['resolved']['fallback']==['I1'] and not n['resolved']['remaining']
    assert next(x for x in n['published']['rows'] if x['ref']=='I1')['tag']==30
    for tags in [[],[0],[31],[4,15],[True]]:
        bad=deepcopy(n)
        bad['resolved']['rows'][0]['tags']=tags
        try:enforce(bad)
        except ValueError:pass
        else:raise AssertionError(tags)
    bad=deepcopy(n['published']);bad['rows'].pop()
    try:FinalOutput.model_validate(bad)
    except ValueError:pass
    else:raise AssertionError('lost amount')
    print('fallback and schema tests passed')
    try:finalize(dict(n,deep={}))
    except ValueError:print('skipped search blocked')
    else:raise AssertionError('missing mandatory search')
    trial=deepcopy(n)
    trial['deep']['accepted']={'I1':[dict(target='I1',ref='test'+str(j),won=v,label='test',tag=4) for j,v in enumerate([700000000000,673900000000])]}
    final=finalize(trial)['resolved']
    assert not final['remaining'] and final['company']==n['resolved']['company']
    assert all(x['ref']!='I1' for x in final['rows'])
    print('replacement without double counting passed')
if __name__=='__main__':regression()

