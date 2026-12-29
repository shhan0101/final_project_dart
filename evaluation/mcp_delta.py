"""Count input differences on the frozen tool-using paths without generating answers."""
import json
import sys
from pathlib import Path
from openai import OpenAI

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'revenue_extraction'))
from batch33_start import folder, read, one, save, trial


def compare(dest, count):
    config, = dest.glob('config-*.json')
    frozen, = config.with_suffix('').glob('frozen-*.json')
    records = read(frozen)
    if records['settings'] != config.name or read(config)['cohort']['detail_input'] != 'auto':
        raise ValueError('expected auto mode')
    results = []
    for x in records['results']:
        groups = {}
        for c in x['calls']:
            if c['role'] not in ('detail','detail_affiliation','detail_after_mcp'):
                continue
            call = read(dest/'calls'/c['file'])
            p = call['input']['parent']
            groups.setdefault((p['table'],p['value']),[]).append(call)
        for (table,cell),calls in groups.items():
            triggers = [c for c in calls if c.get('tool_calls')]
            if not triggers:
                continue
            trigger, = triggers
            follow, = [c for c in calls if c['role']=='detail_after_mcp']
            sections = follow['input']['추가공시']
            if dict(trigger['input'],추가공시=sections) != follow['input']:
                raise ValueError('unpaired request')
            deltas = []
            for c in calls:
                if c['role']=='detail':
                    p = c['input']
                    deltas.append(count(dict(p,추가공시=sections))-count(p))
                elif c is not trigger and c['input']['추가공시'] != sections:
                    raise ValueError('unexpected review input')
            added = sum(deltas)
            actual = sum(c['usage']['input_tokens'] for c in calls)
            overhead = trigger['usage']['input_tokens']
            results.append(dict(company=x['company'],name=trigger['input']['parent']['name'],
                                cell=table+':'+cell,selection_deltas=deltas,actual=actual,
                                trigger=overhead,full=actual+added-overhead,saved=added-overhead,
                                trigger_output=trigger['usage']['output_tokens']))
    return dict(source=frozen.name,method='fixed path, input tokens only, no generation',rows=results)


if __name__=='__main__':
    dest = folder()
    model = one(dest,'cohort')['model']
    client = OpenAI(api_key=trial.pipeline_api_key(),timeout=30,max_retries=0)
    def count(payload):
        return client.responses.input_tokens.count(model=model,input=json.dumps(payload,ensure_ascii=False)).input_tokens
    report = compare(dest,count)
    print(save(trial.PROJECT_ROOT/'outputs'/dest.name,'mcp-delta',report))
    for r in report['rows']:
        print(*r.values())
    print({k:sum(r[k] for r in report['rows']) for k in ('actual','trigger','full','saved','trigger_output')})
