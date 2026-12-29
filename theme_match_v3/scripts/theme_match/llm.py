"""V3 budget for the shared model client."""
MAX_CALLS = 250        # 한 번 실행의 최대 호출 수
MAX_COST = 1.0         # 한 번 실행의 최대 비용(달러)
MAX_TOKENS = 12000     # 답 길이 한도(토큰). 추론 토큰 포함
# 100만 토큰당 (입력, 출력) 달러. 추정값
PRICES = {"gpt-6-luna": (0.10, 0.50)}


class BudgetExceeded(Exception):
    pass


class Budget:
    """한 번 실행에서 쓴 호출 수와 비용."""

    def __init__(self, *, max_calls=MAX_CALLS, max_cost=MAX_COST):
        self.max_calls = max_calls
        self.max_cost = max_cost
        self.calls = 0
        self.cost = 0.0

    def before(self):
        if self.calls >= self.max_calls:
            raise BudgetExceeded(f"호출 수 한도 {self.max_calls}번 도달")
        if self.cost >= self.max_cost:
            raise BudgetExceeded(f"비용 한도 ${self.max_cost} 도달 (${self.cost:.4f})")
        self.calls += 1

    def add(self, model, tin, tout):
        pin, pout = PRICES[model]
        c = (tin * pin + tout * pout) / 1_000_000
        self.cost += c
        return c
