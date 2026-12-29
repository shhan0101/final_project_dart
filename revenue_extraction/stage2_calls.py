"""One company per LangChain session. Keep replay keys and call records stable."""
import json
from hashlib import sha256

import detail_mcp
import selection_trial50 as trial
from batch33_start import read
from detail_pilot import MODEL, save


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def bind_calls(row, packet, cohort, mode, prompts, dest, client, calls):
    """Bind the DART identity and the per-company log to both model callbacks."""
    from revenue_route import reporting_prompt

    reporting = packet.get('revenue') or {}
    lookup = detail_mcp.DetailLookup(row, live=trial.LIVE, mode=mode)
    call_dir = dest / 'calls'

    def request(role, prompt, payload, schema, tools=None):
        inputs = [MODEL, prompt, payload, schema]
        if role in ('detail_affiliation', 'detail_after_mcp'):
            inputs.extend([row['filing_sha'], tools])
        key = digest(inputs)
        files = list(call_dir.glob(key + '-*.json'))
        if files and not cohort.get('source_preflight'):
            path, = files
            rec = read(path)
        elif trial.LIVE:
            from extraction_llm import decide
            response = decide(client, trial.fresh_prompt(prompt), payload, schema, 'decision', 2600, tools)
            rec = dict(role=role, key=key, input=payload, **response)
            path = save(call_dir, key, rec)
        else:
            raise RuntimeError('missing response ' + role)
        if rec['key'] != key:
            raise ValueError('response mismatch')
        call = dict(role=role, file=path.name, usage=rec['usage'])
        if rec.get('tool_calls'):
            call['mcp_tools'] = [v['name'] for v in rec['tool_calls']]
        if '추가공시' in payload:
            call['evidence_chars'] = {str(v['section']): len(v['text']) for v in payload['추가공시']}
        calls.append(call)
        if rec['status'] != 'completed':
            raise ValueError('incomplete ' + role)
        return rec

    def ask(prompt, payload, schema):
        if row.get('currency', 'KRW') != 'KRW':
            payload = dict(payload, currency=row['currency'],
                           금액기준='krw 이름의 필드도 공시 통화 기준 금액이다. 다른 통화의 금액은 제외한다.')
        role = next(k for k, v in prompts.items() if v == prompt)
        prompt = reporting_prompt(prompt, reporting)
        if role == 'detail':
            payload = lookup.selection_input(payload)
        return json.loads(request(role, prompt, payload, schema)['output'])

    def review(payload, schema):
        return lookup.review(request, payload, schema)

    return ask, review
