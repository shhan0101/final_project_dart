"""Run the V2 business-segment rules on frozen DART rows, without DB access."""
import json
import sys
from hashlib import sha256
from pathlib import Path
import selection_trial50 as trial
from batch33_start import folder, one, read, save, MODEL
from detail_pilot import original_bytes
from stage3 import eligible

THEME = trial.PROJECT_ROOT / 'theme_match_v2' / 'scripts' / 'theme_match'
TAXONOMY = THEME / 'themes31.json'


def guard(event, args):
    if event == 'open' and args[0] == str(TAXONOMY) and args[1] == 'r':
        return
    trial.guard(event, args)


def product_rows(x, composition):
    code=x['code']
    if x.get('product_checked'):
        for i,(name,amount,cell,adjustment,*_) in enumerate(x['projection'][0]):
            if not adjustment:
                yield (f'{code}-p{i}',name,amount,x['total'])
    elif eligible(x):
        for i,g in enumerate(composition['groups']):
            for j,p in enumerate(g['parts']):
                if p['kind']!='unallocated' and p['amount'] is not None:
                    yield (f'{code}-g{i}p{j}',g['name']+' / '+p['label'],p['amount'],x['total'])


def prepare(x, matcher, extract, products=None):
    segs = products if products is not None else [
        (f"{x['code']}-{i}", p['name'], p['krw'], x['total'])
        for i, p in enumerate(x['parents']) if not p['adjustment'] and p['krw'] > 0]
    targets = [dict(segment_id=sid, segment_name=name, segment_revenue=amount,
                    company_name=x['company']) for sid, name, amount, _ in segs]
    small = [t for t in targets if matcher.is_other_label(t['segment_name'])
             or (products is None and matcher.is_small(t, segs))]
    targets = [t for t in targets if t not in small]
    parts = extract(original_bytes(x).decode('utf-8-sig'))
    sentences = matcher.split_sentences(parts)
    prompt = matcher.make_prompt(parts, sentences, segs, targets) if targets and sentences else None
    return small, targets, sentences, prompt


def main():
    import match_themes as m
    from report_parts import extract_parts
    from llm import Budget, MAX_TOKENS
    dest = folder()
    cfg = one(dest, 'cohort')
    if not cfg.get('source_preflight') or cfg['period'] != 'CFY2026dTQA':
        raise ValueError('expected frozen 30-company run')
    config, = dest.glob('config-*.json')
    source, = config.with_suffix('').glob('frozen-*.json')
    frozen = read(source)
    if frozen['settings'] != config.name or read(config)['cohort'] != cfg:
        raise ValueError('config mismatch')
    if [x['code'] for x in frozen['results']] != [j['code'] for j in cfg['cohort']]:
        raise ValueError('sample mismatch')
    products='--products' in sys.argv
    jobs=[]
    sources={}
    for x in frozen['results']:
        if x['currency']!='KRW':
            continue
        if products:
            mix=None
            if eligible(x):
                f,=(dest/'composition'/x['code']).glob('frozen-*.json')
                record=read(f)
                if record['filing_sha']!=x['filing_sha'] or record['code']!=x['code']:
                    raise ValueError('composition mismatch')
                sources[x['code']]=f.name
                mix=record['composition']
            rows=list(product_rows(x,mix))
            if rows:
                jobs.append((x,prepare(x,m,extract_parts,rows)))
        elif eligible(x):
            jobs.append((x,prepare(x,m,extract_parts)))
    print('segments',[(x['company'],len(t),len(s),len(p or '')) for x,(s,t,_,p) in jobs],flush=True)
    if not trial.LIVE:
        return
    from openai import OpenAI
    from uuid import uuid4
    client = OpenAI(api_key=trial.pipeline_api_key(), max_retries=0, timeout=180)
    out = dest / ('product_themes' if products else 'theme30')
    out.mkdir()
    budget = Budget()
    system=m.SYSTEM
    if products:
        system+='\n이번 대상은 제품·서비스별 매출 항목이다. / 앞은 상위 분류다. 각 제품 자체의 용도와 매출 근거로 독립 분류하고 회사나 사업부 테마를 일괄 적용하지 않는다. 근거가 부족하면 기타로 둔다. 소액과 0원 항목도 분류한다.'
    meta = save(out,'settings',dict(source=source.name,compositions=sources,model=MODEL,system=system,schema=m.SCHEMA,
        scripts={p.name:sha256(p.read_bytes()).hexdigest() for p in
                 [TAXONOMY, THEME/'match_themes.py', THEME/'report_parts.py',Path(__file__)]}))
    paths = []
    for x,(small, targets, sentences, prompt) in jobs:
        result = dict(code=x['code'],receipt=x['receipt'],filing_sha=x['filing_sha'],
                      mappings=[dict(**t,theme=m.ETC,reason='공시 항목명 기준 기타 고정'
                                     if m.is_other_label(t['segment_name']) else '1% 미만',subs=[]) for t in small])
        answers = []
        if prompt:
            budget.before()
            instructions = 'Request ID: '+uuid4().hex+'\n'+system
            response = client.responses.create(model=MODEL,store=False,instructions=instructions,
                input=prompt,max_output_tokens=MAX_TOKENS,
                text={'format':dict(type='json_schema',name='themes',strict=True,schema=m.SCHEMA)})
            usage = response.usage.model_dump()
            budget.add(MODEL,usage['input_tokens'],usage['output_tokens'])
            result.update(id=response.id,usage=usage,status=response.status,input=prompt,
                          instructions=instructions,output=response.output_text)
            if response.status=='completed':
                answers=json.loads(response.output_text)['segments']
        for t in targets:
            hits=[a for a in answers if a['segment_id']==t['segment_id']]
            if len(hits)!=1 or m.check(hits[0],sentences)!='통과':
                result['mappings'].append(dict(**t,theme=None,reason='근거 또는 응답 확인 필요'))
                continue
            ans=hits[0]
            evidence=sentences[ans['evidence']-1] if ans['evidence'] else None
            result['mappings'].append(dict(**t,theme=ans['theme'],reason=ans['reason'],
                                          evidence=evidence,subs=m.secondary(ans,sentences)))
        paths.append(save(out,x['code'],result).name)
        print(x['company'],len(result['mappings']),flush=True)
    print(save(out,'frozen',dict(settings=meta.name,files=paths)))


if __name__=='__main__':
    trial.LIVE='--live' in sys.argv
    sys.addaudithook(guard)
    sys.path.insert(0,str(THEME))
    main()
