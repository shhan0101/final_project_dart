"""DART-only 50-filing trial. Offline by default, bounded review and exploration."""
from pipeline_paths import DART_ARCHIVE, EXPERIMENTS, PROJECT_ROOT, RESULTS, CODE_DIR as HERE, CANDIDATES as BASE, DART_XML
import argparse, json, re, sys, os
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path


LIVE=__name__=='__main__' and '--live' in sys.argv

def fresh_prompt(prompt):
    if any(a.startswith('--from30=') for a in sys.argv):
        from uuid import uuid4
        return 'Request ID: '+uuid4().hex+'\n'+prompt
    return prompt

def pipeline_api_key():
    """Select credentials for this run only. Never serialize the key."""
    from dotenv import dotenv_values
    env = dotenv_values(PROJECT_ROOT / '.env', interpolate=False)
    names = ('OPENAI_API_KEY2', 'OPENAI_API_KEY_2', 'API_KEY2', 'API-KEY2') if '--key2' in sys.argv else ('OPENAI_API_KEY',)
    for name in names:
        key = (env.get(name) or '').strip()
        if key:
            return key
    raise RuntimeError(f"Missing {names[0]} in project .env")


# The local MCP SDK loads only these bundled JSON Schema definitions on import.
_SCHEMA_ROOT=EXPERIMENTS/'.venv'/'Lib'/'site-packages'/'jsonschema_specifications'/'schemas'
_METASCHEMAS={_SCHEMA_ROOT/('draft'+n)/'metaschema.json' for n in ('3','4','6','7','201909','202012')}

def guard(event,args):
    if not LIVE and event.startswith('socket.'):
        raise PermissionError(event)
    if event!='open' or not isinstance(args[0],str):
        return
    p=Path(os.path.abspath(args[0]))
    if p in _METASCHEMAS and args[1]=='r' and p.resolve()==p:
        return
    if p == DART_ARCHIVE/'xml_index.csv' and args[1]=='r' and p.resolve()==p:
        return
    if p.is_relative_to(BASE):
        return
    if not LIVE and '--replay' in sys.argv and p==EXPERIMENTS/'stage1_replay.json':
        return
    if p.is_relative_to(DART_XML) and p.suffix=='.xml':
        return
    if p.is_relative_to(RESULTS) or p.suffix.lower() in {'.csv','.xls','.xlsx','.sqlite','.db','.jsonl','.xml','.tsv','.json'}:
        raise PermissionError(p)

if __name__=='__main__':
    sys.addaudithook(guard)


def sample(rows):
    from choose_filing_table import FORBIDDEN, SCALES
    groups={}
    for r in rows:
        if not (r['statement'].get('TQA') or 0)>0:
            continue
        ids={g['table'] for g in r['candidates'] if g['gap'] is not None and
             abs(g['gap'])*2<=(len(g['rows'])+1)*SCALES[g['unit']] and not FORBIDDEN.search(g['axis'])}
        if ids:
            level=1 if len(ids)==1 else 2 if len(ids)<=4 else 3
            groups.setdefault((r['market'],level),[]).append(r)
    key=lambda r: sha256(('202609-table-selection-v1/'+r['code']).encode()).hexdigest()
    for market in ('KOSPI','KOSDAQ'):
        for level,n in [(1,5),(2,10),(3,10)]:
            chosen=sorted(groups[market,level],key=key)[:n]
            assert len(chosen)==n
            for r in chosen:
                yield r,level

def prepare(job):
    from choose_filing_table import ROOT, payload
    r,level=job
    raw=(ROOT/r['code']/(r['receipt']+'.xml')).read_bytes()
    if sha256(raw).hexdigest()!=r['sha']:
        raise ValueError('filing changed')
    lookup={}
    merged=[]
    p=payload(r,raw.decode('utf-8-sig'),lookup,merged)
    return dict(market=r['market'],level=level,sha=r['sha'],payload=p,lookup=lookup,merged=merged)

def paired_jobs(rows):
    # Only the pre-model filing IDs and strata, never previous answers or evaluation rows.
    key='cbc17c3d33f9f5fec551925b667d126d58730e27d3508605933fb3027fa6c614'
    digest='1f66431b1bbac931e70fd6abf019a9c2d16811676bedfe015b8d46c5196fb6d9'
    data=(BASE/key/'trial50'/('packets-'+digest+'.json')).read_bytes()
    if sha256(data).hexdigest()!=digest:
        raise ValueError('previous sample changed')
    current={r['code']:r for r in rows}
    for old in json.loads(data)['packets']:
        r=current[old['payload']['code']]
        if r['sha']!=old['sha'] or r['receipt']!=old['payload']['receipt']:
            raise ValueError('different filing')
        yield r,old['level']

def main():
    from choose_filing_table import ROOT, PROMPT, live_run, routing, ask, save
    ap=argparse.ArgumentParser()
    ap.add_argument('key')
    ap.add_argument('--live',action='store_true')
    ap.add_argument('--paired',action='store_true')
    args=ap.parse_args()
    if not re.fullmatch('[a-f0-9]{64}',args.key):
        raise ValueError('invalid run')
    base=BASE/args.key
    raw=(base/'filings.jsonl').read_bytes()
    if sha256(raw).hexdigest()!=args.key:
        raise ValueError('input changed')
    choose_jobs=paired_jobs if args.paired else sample
    jobs=list(choose_jobs(map(json.loads,raw.splitlines())))
    assert len({r['code'] for r,_ in jobs})==len(jobs)==50
    packets=[prepare(j) for j in jobs]
    inputs=save(base/'trial50','packets',dict(run=args.key,prompt=PROMPT,packets=packets))
    route=save(base/'trial50','routing',routing())
    print(inputs,flush=True)
    print('ready',sum(bool(x['payload']['options']) for x in packets),flush=True)
    if not args.live:
        return
    from dotenv import dotenv_values
    model=dotenv_values(PROJECT_ROOT / '.env')['THEME_MODEL']
    if not re.fullmatch('[a-zA-Z0-9._-]+',model):
        raise ValueError('model')
    previous=inputs.parent/(inputs.stem+'-'+model)
    dest=previous/route.stem
    dest.mkdir(exist_ok=True)
    def process(packet):
        p=packet['payload']
        code=p['code']
        def xml():
            raw=(ROOT/code/(p['receipt']+'.xml')).read_bytes()
            if sha256(raw).hexdigest()!=packet['sha']:
                raise RuntimeError('공시 해시 불일치')
            return raw.decode('utf-8-sig')
        saved=list(dest.glob(code+'-*.json')) or list(previous.glob(code+'-*.json'))
        first=ask
        if saved:
            if len(saved)!=1:
                raise ValueError('응답 파일 중복')
            data=saved[0].read_bytes()
            if sha256(data).hexdigest()!=saved[0].stem.split('-')[-1]:
                raise ValueError('응답 해시 불일치')
            record=json.loads(data)
            if record['input']!=inputs.name or record['code']!=code or record['model']!=model:
                raise ValueError('응답 입력 불일치')
            if saved[0].parent==dest:
                if record['routing']!=route.name:
                    raise ValueError('검토 경로 불일치')
                return record
            prior=record['result']
            answer=prior.get('model_number') if prior.get('source')=='weighted_fallback' else prior.get('number')
            if answer is not None:
                first=lambda _: answer
        result=live_run(p,packet['lookup'],xml,first)
        record=dict(input=inputs.name,routing=route.name,model=model,code=code,result=result,
                    first_cache=saved[0].name if first is not ask else None)
        save(dest,code,record)
        selected=result.get('selected')
        if selected is None:
            print(code,'unresolved',result.get('reason',''),flush=True)
        else:
            print(code,result['source'],selected['table'],result.get('number',''),flush=True)
        return record
    # Stop on connection or account errors before scheduling the other companies.
    records=[process(packets[0])]
    with ThreadPoolExecutor(5) as pool:
        records.extend(pool.map(process,packets[1:]))
    print(save(dest,'results',records))

if __name__=='__main__':
    main()
