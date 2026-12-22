"""Validate frozen calls offline. Live mode only starts missing child searches."""
import sys
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
from detail_pilot import (OUT,MODEL,Path,json,sha256,pinned,save,frozen_pairs,filing,parent_rows,
                          expand,reconcile,DETAIL,PARENT,candidates)

PLAN='dced2b714fa976cc3f69b9fff9f88ada672b0d84c6a77af7f569803b75d7e8c0'
RUN='477754187e978af3e67d036016ee9fe23bc87aaf0341c70376b14a0786df60d7'
def main():
    root=OUT/'detail_pilot'/('plan-'+PLAN)
    spec=pinned(root.with_suffix('.json'),PLAN)
    assert spec['model']==MODEL and spec['prompts'][2:]==[PARENT,DETAIL]
    rows=pinned(root/f'frozen-{RUN}.json',RUN)['results']
    lookup={r['code']:(r,p) for r,p in frozen_pairs()}
    dest=root/'resolved'
    pending=[]
    for row in rows:
        r,p=lookup[row['code']]
        tables=filing(r)
        original=iter(row['calls'])
        def replay(prompt,payload,schema):
            path=root/next(original)
            rec=pinned(path,path.stem.split('-')[-1])
            assert rec['input']==payload and spec['prompts'][rec['prompt']]==prompt
            return json.loads(rec['output'])
        parts,gap=parent_rows(r,tables[int(r['table'][1:])],replay)
        row.update(parents=parts,gap=gap,details=[],scanned=len(tables))
        failed=row.pop('error',None)
        if failed:
            assert len(row['calls'])==1
            row['recovered']=failed
        for part in parts:
            if part['adjustment'] or part['krw']<=0:continue
            if failed:
                pending.append((row,part,tables,p['payload']['overview']))
            else:
                row['details'].append(expand(part,tables,p['payload']['overview'],replay))
        assert next(original,None) is None
        print(row['company'],gap,[(x['status'],x.get('error')) for x in row['details']])
    print('pending',len(pending),flush=True)
    if not trial.LIVE:return
    from dotenv import dotenv_values
    from openai import OpenAI
    client=OpenAI(api_key=dotenv_values(trial.HERE.parents[1]/'.env')['OPENAI_API_KEY'],timeout=120,max_retries=0)
    dest.mkdir(exist_ok=False)
    for row,part,tables,overview in pending:
        def ask(prompt,payload,schema):
            assert prompt==DETAIL
            response=client.responses.create(model=MODEL,instructions=prompt,store=False,
                input=json.dumps(payload,ensure_ascii=False),max_output_tokens=2400,
                text={'format':dict(type='json_schema',name='selection',strict=True,schema=schema)})
            rec=dict(id=response.id,usage=response.usage.model_dump(),status=response.status,
                     prompt=3,input=payload,output=response.output_text)
            row['calls'].append('resolved/'+save(dest,row['code'],rec).name)
            if response.status!='completed':raise ValueError('model incomplete')
            return json.loads(response.output_text)
        det=expand(part,tables,overview,ask)
        row['details'].append(det)
        print(row['company'],part['name'],det['status'],flush=True)
    for row in rows:reconcile(row['details'])
    hashes={f:sha256(Path(__file__).with_name(f).read_bytes()).hexdigest()
            for f in ('detail_pilot.py','resume_remaining.py')}
    print(save(dest,'frozen',dict(source=RUN,scripts=hashes,results=rows)))
if __name__=='__main__':
    main()
