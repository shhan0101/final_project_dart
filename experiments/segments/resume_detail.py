"""Resume the pilot from frozen model outputs. Only unstarted OTHER jobs call the API."""
import sys
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
from detail_pilot import (OUT, MODEL, RUN, MAX_OTHER, Path, json, pinned, save, sha256,
                          frozen_pairs, filing, expand, reconcile, reselect, parent_rows, original_bytes)

BASE='f3674fb3fb475f4d06c4947f3fe7c43d4c5f11734daa3efea68234cbfe1f86a4'
FROZEN='6c806c4c22373c2ff7334859c9e170971f6e74be9ad43cfe2e4dd73d1382cf47'

def main():
    root=OUT/'detail_pilot'/('plan-'+BASE)
    plan=pinned(root.with_suffix('.json'),BASE)
    assert plan['source']==RUN and plan['model']==MODEL
    # Once sealed, verify the original pilot in place. The later cohort uses
    # different scope prompts and must not be substituted for the old run.
    sealed='e1f2bb67a5c559e8fafea22d47f370ea06e6e333555e66ec52306a3913827e90'
    path=root/'resume'/f'frozen-{sealed}.json'
    if path.exists():
        from detail_pilot import Grid, amount
        final=pinned(path,sealed)
        assert final['base']==FROZEN
        for row in final['results']:
            tables=filing(row)
            for filename in row['calls']:
                f=root/filename
                pinned(f,f.stem.split('-')[-1])
            for cell in row.get('parents',[])+[c for d in row.get('details',[]) for c in d['children']]:
                t=tables[int(cell['table'][1:])]
                Grid(t)
                assert t.cells[cell['label']]==cell['name'] and amount(t,cell['value'])==cell['krw']
        print('Verified sealed pilot',sealed)
        return
    results=pinned(root/f'frozen-{FROZEN}.json',FROZEN)['results']
    jobs={r['code']:(r,p) for r,p in frozen_pairs()}
    pending=[]
    for rec in results:
        r,p=jobs[rec['code']]
        assert r['filing_sha']==rec['filing_sha']
        if rec.get('error'):
            assert rec['initial_level']=='OTHER' and not rec['calls']
            from table_only_preview import prepare_bytes
            a,b=prepare_bytes(p,original_bytes(r))
            assert b[r['number']][1]==r['raw']
            pending.append(rec)
            continue
        calls=iter(rec['calls'])
        def replay(prompt,payload,schema):
            fn=next(calls)
            response=pinned(root/fn,fn[:-5].split('-')[-1])
            assert prompt==plan['prompts'][response['prompt']] and response['input']==payload
            return json.loads(response['output'])
        if rec['initial_level']=='SEGMENT':
            tables=filing(r)
            parts,gap=parent_rows(r,tables[int(r['table'][1:])],replay)
            assert parts==rec['parents'] and gap==rec['gap']
            details=[expand(x,tables,p['payload']['overview'],replay) for x in parts
                     if not x['adjustment'] and x['krw']>0]
            reconcile(details)
            rec['details']=details
            print(rec['company'],[(v['parent']['name'],v['status'],v['unallocated']) for v in details])
        elif rec['initial_level']=='OTHER':
            assert reselect(r,p,replay)['trace']==rec['trace']
        assert next(calls,None) is None
    print('pending',len(pending),flush=True)
    if not trial.LIVE:return
    from dotenv import dotenv_values
    from openai import OpenAI
    client=OpenAI(api_key=dotenv_values(trial.HERE.parents[1]/'.env')['OPENAI_API_KEY'],timeout=120,max_retries=0)
    dest=root/'resume'
    dest.mkdir(exist_ok=False)
    for rec in pending:
        r,p=jobs[rec['code']]
        def ask(prompt,payload,schema):
            assert len(rec['calls'])<2*MAX_OTHER
            response=client.responses.create(model=MODEL,instructions=prompt,store=False,
                input=json.dumps(payload,ensure_ascii=False),max_output_tokens=2400,
                text={'format':dict(type='json_schema',name='selection',strict=True,schema=schema)})
            call=dict(id=response.id,usage=response.usage.model_dump(),status=response.status,
                      prompt=plan['prompts'].index(prompt),input=payload,output=response.output_text)
            rec['calls'].append('resume/'+save(dest,r['code'],call).name)
            if response.status!='completed':raise ValueError('model incomplete')
            return json.loads(response.output_text)
        rec.update(reselect(r,p,ask))
        rec['recovered']=rec.pop('error')
        print(rec['company'],rec['trace'])
    hashes={f:sha256(Path(__file__).with_name(f).read_bytes()).hexdigest()
            for f in ('detail_pilot.py','resume_detail.py','table_only_preview.py')}
    print(save(dest,'frozen',dict(base=FROZEN,scripts=hashes,results=results)))

if __name__=='__main__':
    main()
