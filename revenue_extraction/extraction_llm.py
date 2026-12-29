"""LangChain Responses API boundary for the two extraction stages."""
import json

from langchain_openai import ChatOpenAI
from langsmith import tracing_context


def extraction_model(model, api_key, timeout, **options):
    return ChatOpenAI(model=model, api_key=api_key, timeout=timeout,
                      max_retries=0, use_responses_api=True, cache=False, **options)


def decide(model, prompt, payload, schema, name, limit, tools=None):
    options = dict(instructions=prompt, store=False, max_output_tokens=limit,
                   text={"format": dict(type="json_schema", name=name,
                                        strict=True, schema=schema)})
    if tools:
        options.update(tools=tools, tool_choice="auto", parallel_tool_calls=False)
    with tracing_context(enabled=False):
        message = model.bind(**options).invoke(json.dumps(payload, ensure_ascii=False))
    if message.invalid_tool_calls:
        raise ValueError("Invalid extraction tool arguments")
    meta = message.response_metadata
    usage = message.usage_metadata
    if not usage:
        raise ValueError("Missing token usage")

    # LangChain prefixes detail keys for non-default service tiers.
    def tokens(group, suffix):
        return sum(v or 0 for k, v in usage.get(group, {}).items() if k.endswith(suffix))

    counts = {k: usage[k] for k in ("input_tokens", "output_tokens", "total_tokens")}
    counts.update(input_tokens_details=dict(cached_tokens=tokens("input_token_details", "cache_read")),
                  output_tokens_details=dict(reasoning_tokens=tokens("output_token_details", "reasoning")))
    result = dict(id=meta["id"], status=meta["status"], output=message.text, usage=counts)
    if tools:
        result["tool_calls"] = [
            dict(name=call["name"], call_id=call["id"], arguments=json.dumps(call["args"]))
            for call in message.tool_calls
        ]
    return result
