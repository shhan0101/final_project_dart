"""OpenAI를 불러 정해진 형식의 JSON 답을 받고, 호출 수와 비용 한도를 지킨다."""
import json
import time

MAX_CALLS = 250        # 한 번 실행의 최대 호출 수
MAX_COST = 1.0         # 한 번 실행의 최대 비용(달러)
MAX_TOKENS = 12000     # 답 길이 한도(토큰). 추론 토큰 포함
TIMEOUT = 60           # 한 호출의 대기 시간(초)
NET_RETRIES = 2        # 네트워크 오류가 났을 때 다시 시도하는 횟수

# 100만 토큰당 (입력, 출력) 달러. 추정값
PRICES = {"gpt-6-luna": (0.10, 0.50)}


class BudgetExceeded(Exception):
    pass


class CallFailed(Exception):
    pass


class Budget:
    """한 번 실행에서 쓴 호출 수와 비용."""

    def __init__(self):
        self.calls = 0
        self.cost = 0.0

    def before(self):
        if self.calls >= MAX_CALLS:
            raise BudgetExceeded(f"호출 수 한도 {MAX_CALLS}번 도달")
        if self.cost >= MAX_COST:
            raise BudgetExceeded(f"비용 한도 ${MAX_COST} 도달 (${self.cost:.4f})")
        self.calls += 1

    def add(self, model, tin, tout):
        pin, pout = PRICES[model]
        c = (tin * pin + tout * pout) / 1_000_000
        self.cost += c
        return c


def _gpt(model, system, user, schema):
    import openai
    from pathlib import Path
    from dotenv import dotenv_values
    # 환경변수보다 .env 값을 먼저 쓴다
    key = dotenv_values(Path(__file__).resolve().parents[2] / ".env")["OPENAI_API_KEY"]
    client = openai.OpenAI(api_key=key, timeout=TIMEOUT, max_retries=NET_RETRIES)
    return client.chat.completions.create(
        model=model, max_completion_tokens=MAX_TOKENS,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format={"type": "json_schema",
                         "json_schema": {"name": "answer", "schema": schema, "strict": True}},
    )


def call_json(model, system, user, schema, budget, log, **meta):
    """AI를 한 번 불러 JSON(dict)을 돌려준다. 호출마다 log(dict)에 한 줄 남긴다."""
    budget.before()
    t0 = time.time()
    entry = {"model": model, **meta}
    try:
        r = _gpt(model, system, user, schema)
        tin, tout = r.usage.prompt_tokens, r.usage.completion_tokens
        entry.update(in_tokens=tin, out_tokens=tout, cost=budget.add(model, tin, tout))  # 잘린 답도 요금이 나오므로 먼저 더한다
        ch = r.choices[0]
        if ch.finish_reason != "stop" or ch.message.refusal:
            raise CallFailed(f"finish_reason={ch.finish_reason} refusal={ch.message.refusal}")
        return json.loads(ch.message.content)
    except Exception as e:
        entry["error"] = f"{type(e).__name__}: {e}"
        raise CallFailed(entry["error"]) from e
    finally:
        entry["seconds"] = round(time.time() - t0, 2)
        log(entry)
