"""Review frozen table selections. Default is offline replay, --live enables API calls."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import sys
import selection_trial50 as trial

if __name__ == '__main__':
    trial.LIVE = '--live' in sys.argv
    sys.addaudithook(trial.guard)

from run_table_only50 import INPUT, KEY, FOLDER, DEST, MODEL, pinned, prepare, save
from segment_gate import handoff, CHECK, RESELECT

DEFAULT_RUN = 'b55aea687e069d8e910b29b12cc356f588cc14d020a4de0d9f4b330120661918'


def process(run, client=None):
    if len(run) != 64 or any(c not in '0123456789abcdef' for c in run):
        raise ValueError('Invalid selection hash')
    source = pinned(DEST / f'frozen-{run}.json', run)
    if source['packets'] != KEY or source['input'] != INPUT:
        raise ValueError('Input mismatch')
    packets = pinned(FOLDER / f'packets-{KEY}.json', KEY)['packets']
    jobs = []
    for row, packet in zip(source['results'], packets, strict=True):
        if row['code'] != packet['payload']['code'] or row['filing_sha'] != packet['sha']:
            raise ValueError('Filing mismatch')
        public, private = prepare(packet)
        jobs.append((row, public, private))

    dest = DEST / ('gate-' + run[:16])
    def review(job):
        row, public, private = job
        calls = []
        def ask(prompt, payload, allowed):
            config = dict(model=MODEL, instructions=prompt, input=payload,
                          allowed=allowed, max_output_tokens=1000)
            key = sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
            saved = list(dest.glob(key+'-*.json'))
            if saved:
                path, = saved
                record = pinned(path, path.stem.split('-')[-1])
                if record['request'] != key:
                    raise ValueError('Request mismatch')
            else:
                if client is None:
                    raise ValueError('No saved gate decision. Use --live to run the model.')
                schema = dict(type='object', properties={'number':dict(type='integer',enum=allowed)},
                              required=['number'], additionalProperties=False)
                r = client.responses.create(model=MODEL, store=False, instructions=prompt,
                        input=json.dumps(payload,ensure_ascii=False), max_output_tokens=1000,
                        text={'format':dict(type='json_schema',name='segment_table',strict=True,schema=schema)})
                if r.status != 'completed':
                    raise ValueError(r.status)
                number = json.loads(r.output_text)['number']
                if type(number) is not int or number not in allowed:
                    raise ValueError('Unexpected response')
                record = dict(request=key, id=r.id, model=r.model, number=number,
                              allowed=allowed, usage=r.usage.model_dump())
                save(dest, key, record)
            calls.append(record)
            return record['number']
        result = handoff(row, public, private, ask)
        return dict(**result, calls=calls)

    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(review, jobs))
    print(Counter(r['status'] for r in results))
    return save(dest, 'handoff', dict(source=run, model=MODEL, retries=0, period=source['period'],
                check=CHECK, reselect=RESELECT, results=results))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--run',default=DEFAULT_RUN)
    args = parser.parse_args()
    client = None
    if args.live:
        from dotenv import dotenv_values
        from openai import OpenAI
        env = dotenv_values(trial.HERE.parents[1]/'.env')
        client = OpenAI(api_key=env['OPENAI_API_KEY'], max_retries=0, timeout=90)
    print(process(args.run, client))
