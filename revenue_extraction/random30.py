"""DART-only fresh sample. No evaluation data or prior decisions."""
from report_period import ACTIVE as PERIOD_SPEC
import sys, re, json, random
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import selection_trial50 as trial
if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(trial.guard)
from run_table_only50 import KEY, FOLDER, MODEL, pinned, save, prepare
from all_table_candidates import ROOT, scan, clean
from segment_gate import RULES, CHECK, RESELECT, FINAL, ModelFailure, handoff

SEED = 2026121730
DEST = FOLDER.parent / f'new-{SEED}'
SELECT = RULES + """
당기 누적 실적과 대상 연결 범위가 일치하는 표를 선택하십시오. 상위 사업부 구성이 명확하며 순매출·외부매출 또는 연결조정을 파악할 수 있는 표를 우선합니다. 적합한 사업부 표가 없다면 구체적인 제품군·서비스 또는 단일 사업 매출 구성을 택하십시오. 전사 손익계산서와 수주 내역은 피하십시오. 적합한 후보가 전혀 없으면 0을 반환하십시오."""
_V1_REPLAY_FORCE = RULES + """
독립적으로 판단하십시오. 모든 후보가 불완전해도 매출 구성을 가장 잘 보여주는 표 하나를 선택하십시오. 0은 허용되지 않습니다."""


def sample():
    prior = {p['payload']['code'] for p in pinned(FOLDER/f'packets-{KEY}.json',KEY)['packets']}
    data = (FOLDER.parent/'filings.jsonl').read_bytes()
    assert sha256(data).hexdigest()==FOLDER.parent.name and len(prior)==50
    pool = [r for r in map(json.loads,data.splitlines()) if r['code'] not in prior
            and r['receipt'] and (r['statement'].get('TQA') or 0)>0]
    random.Random(SEED).shuffle(pool)
    selected, excluded = [], []
    for r in pool:
        code = r['code']
        raw = (ROOT/code/(r['receipt']+'.xml')).read_bytes()
        assert sha256(raw).hexdigest()==r['sha']
        xml = raw.decode('utf-8-sig')
        if re.search(r'중단영업|영업중단|중단사업|사업중단|discontinuedoperations?',re.sub(r'\s+','',clean(xml)),re.I):
            excluded.append(code)
            continue
        selected.append(tuple(r[k] for k in ('market','code','name','receipt','sha','statement')))
        if len(selected)==30:
            break
    codes = {job[1] for job in selected}
    assert len(codes)==30 and not codes & prior
    manifest = save(DEST,'sample',dict(seed=SEED,previous=KEY,pool=len(pool),excluded=excluded,
        period='CFY2026dTQA',jobs=selected,model=MODEL,retries=0,select=SELECT,check=CHECK,reselect=RESELECT))
    print(manifest.name, len(excluded),flush=True)
    path = DEST/manifest.stem
    cached = list(path.glob('packets-*.json'))
    if cached:
        file, = cached
        return path,pinned(file,file.stem.split('-')[-1])
    packets=[]
    for job in selected:
        packet=trial.prepare((scan(job),None))
        packets.append(packet)
        print(job[1],job[2],len(prepare(packet)[1]),flush=True)
    save(path,'packets',packets)
    return path,packets


def run(path,packets,replay=None):
    if replay is None:
        from openai import APIError
        from extraction_llm import extraction_model, decide
        client=extraction_model(MODEL,trial.pipeline_api_key(),90)

    def choose(packet):
        from revenue_route import route_selection,reporting_prompt
        revenue=packet.get('revenue') if replay is None else None
        p=packet['payload']
        public,private=prepare(packet)
        calls=[]
        def ask(prompt, payload, allowed):
            stage={SELECT:'select',CHECK:'check',RESELECT:'reselect',FINAL:'force'}.get(prompt)
            prompt=reporting_prompt(prompt,revenue)
            key=sha256(json.dumps([MODEL,prompt,payload,allowed],sort_keys=True).encode()).hexdigest()
            files=list(path.glob(key+'-*.json'))
            if replay is not None:
                rec=replay[key]
            elif files and not any(a.startswith('--from30=') for a in sys.argv):
                f,=files
                rec=pinned(f,f.stem.split('-')[-1])
            else:
                schema=dict(type='object',properties={'number':dict(type='integer',enum=allowed)},
                            required=['number'],additionalProperties=False)
                rec=dict(stage=stage,
                         key=key,allowed=allowed,number=None)
                if revenue:rec.update(input=payload,prompt=prompt)
                try:
                    response=decide(client,trial.fresh_prompt(prompt),payload,schema,'pick',1000)
                    rec.update(id=response['id'],usage=response['usage'])
                    if response['status']=='completed':
                        answer=json.loads(response['output'])
                        rec['number']=answer['number']
                except (APIError,ValueError,KeyError,TypeError) as error:
                    if isinstance(error,APIError):
                        raise RuntimeError(f"Model request failed: {type(error).__name__} {getattr(error,'status_code',None)} {getattr(error,'code',None)}") from None
                    rec['error']=type(error).__name__
                save(path,key,rec)
            if rec['key']!=key:
                raise ValueError('Invalid request hash')
            calls.append(rec)
            if type(rec['number']) is not int or rec['number'] not in allowed:
                raise ModelFailure('Missing or invalid decision')
            return rec['number']
        row=dict(code=p['code'],company=p['company'],scope=p['scope'],total=p['total_won'],
                 receipt=p['receipt'],filing_sha=packet['sha'])
        if revenue:
            row.update(scope=revenue['scope'],total=revenue['total'])
        if replay is not None:
            # Reproduce the archived 30-company v1 run offline only.
            n=ask(SELECT,public,[0,*private])
            if not n:
                row['first']=0
                n=ask(_V1_REPLAY_FORCE,public,list(private))
            row.update(number=n,table=private[n][0],raw=private[n][1])
        from tagged_segments import choose_tagged
        if revenue:
            result=route_selection(row,revenue,public,private,ask,SELECT)
        else:
            result=choose_tagged(packet,private,row) if replay is None else None
        if result is None:
            result=handoff(row,public,private,ask,SELECT if replay is None else None)
        print(p['code'],result['original_number'],result['number'],result['status'],flush=True)
        return dict(**result,calls=calls,count=len(private),market=packet['market'])

    with ThreadPoolExecutor(5) as pool:
        rows=list(pool.map(choose,packets))
    assert len({r['code'] for r in rows})==len(packets)
    packet_file,=path.glob('packets-*.json')
    result=save(path,'replay' if replay is not None else 'reviewed',
                dict(sample=path.name,model=MODEL,period=PERIOD_SPEC.context,
                     packets=packet_file.name,results=rows))
    print(result)
    return rows


if __name__=='__main__':
    if trial.LIVE:
        # Reuse the original packet set if present, otherwise rebuild it offline first.
        path=DEST/'sample-4b2784a936ee1b1bb32daa01bfaa8a59dd9bc1f739bf00b24b57b3255af4bf1f'
        if not path.exists():
            path,_=sample()
        cfg=pinned(path.with_suffix('.json'),path.name[7:])
        assert [cfg[k] for k in ('select','check')]==[SELECT,CHECK]
        f,=path.glob('packets-*.json')
        packets=pinned(f,f.stem.split('-')[-1])
        assert [p['payload']['code'] for p in packets]==[job[1] for job in cfg['jobs']]
        batch=path/'bounded-v2'
        save(batch,'packets',packets)
        save(batch,'settings',dict(source=f.name,select=SELECT,check=CHECK,reselect=RESELECT,
             final=FINAL,retries=0,model=MODEL,max_output_tokens=1000))
        run(batch,packets)
    else:
        sample()
