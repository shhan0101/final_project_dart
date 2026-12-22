"""Replay the frozen SEGMENT anchor and run basis_search + fresh detail calls."""
import sys
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
import json
from hashlib import sha256
from pathlib import Path
from detail_pilot import (OUT,MODEL,pinned,filing,save,amount,expand,reconcile,DETAIL,SCALES)
from period_gate import statement
from segment_basis import basis_search

def read(p):
    return pinned(p,p.stem.split('-')[-1])

def run(code):
    source,=(OUT/'detail_pilot').rglob('result-'+code+'-*.json')
    row=read(source)
    st=statement(code,row['receipt'])
    if row['initial_level']!='SEGMENT' or row['total']!=st['TQA'] or st['scope']!='연결':
        raise ValueError('unexpected scope')
    tables=filing(dict(row,scope=st['scope']))
    parts=row['parents']
    anchor=tables[int(row['table'][1:])]
    if not anchor.grid or any(amount(anchor,p['value'])!=p['krw'] for p in parts):
        raise ValueError('anchor changed')
    gap=sum(p['krw'] for p in parts)-row['total']
    if 2*abs(gap)>(len(parts)+1)*SCALES[anchor.unit]:
        raise ValueError('anchor gap')
    overview=next(a['overview'] for name in row['calls']
                  if 'overview' in (a:=read(source.parent/name)['input']))
    state=basis_search(parts,tables,row['total'])
    parents=[p for p in parts if not p['adjustment'] and p['krw']>0]
    scripts={n:sha256(Path(n+'.py').read_bytes()).hexdigest()
             for n in ('run_basis_detail','segment_basis','detail_pilot')}
    manifest=save(OUT/'basis_detail'/code,'settings',dict(source=source.name,filing_sha=row['filing_sha'],
        scope=st['scope'],period='CFY2026dTQA',model=MODEL,prompt=DETAIL,retries=0,limit=len(parents),
        basis=state,scripts=scripts))
    dest=manifest.with_suffix('')
    print(state['status'],manifest,flush=True)
    if '--live' not in sys.argv and '--replay' not in sys.argv:
        return
    if trial.LIVE:
        from dotenv import dotenv_values
        from openai import OpenAI
        client=OpenAI(api_key=dotenv_values(trial.HERE.parents[1]/'.env')['OPENAI_API_KEY'],
                      timeout=120,max_retries=0)
    calls=[]
    def ask(prompt,payload,schema):
        tag='call-'+payload['parent']['value']
        files=list(dest.glob(tag+'-*.json'))
        if files:
            f,=files
            rec=read(f)
            if rec['input']!=payload:
                raise ValueError('replay mismatch')
        elif trial.LIVE:
            resp=client.responses.create(model=MODEL,instructions=prompt,store=False,
                input=json.dumps(payload,ensure_ascii=False),max_output_tokens=2400,
                text={'format':dict(type='json_schema',name='detail',strict=True,schema=schema)})
            rec=dict(input=payload,output=resp.output_text,usage=resp.usage.model_dump(),status=resp.status)
            f=save(dest,tag,rec)
        else:
            raise ValueError('missing response')
        if rec['status']!='completed':
            raise ValueError('incomplete')
        calls.append(f.name)
        return json.loads(rec['output'])
    details=[expand(p,tables,overview,ask,state['segments'][p['value']]) for p in parents]
    reconcile(details)
    for d in details:
        print(d['parent']['name'],d['status'],d['amount_hits'],d.get('reason'),d.get('error'),
              [(c['name'],c['krw']) for c in d['children']])
    print(save(dest,'frozen',dict(settings=manifest.name,calls=calls,parents=parts,details=details,
        adjustment_included=True,source_total=row['total'],gap=gap,basis_search=state)))

if __name__=='__main__':
    run(sys.argv[1])
