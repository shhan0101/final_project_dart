"""Vercel 파이썬 배포에 꼭 있어야 하는 웹 시작 파일. 수집은 queues/collect.py가 하고, 웹 주소는 어떤 요청에도 404만 돌려줌"""


async def app(scope, receive, reply):
    if scope["type"] == "lifespan":
        while (await receive())["type"] != "lifespan.shutdown":
            await reply({"type": "lifespan.startup.complete"})
        await reply({"type": "lifespan.shutdown.complete"})
    elif scope["type"] == "http":
        await reply({"type": "http.response.start", "status": 404, "headers": []})
        await reply({"type": "http.response.body", "body": b""})
