import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_openai import ChatOpenAI

import api
import hybrid as h


def test_langchain_schema(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(h.c,'out',tmp_path)
    def answer(request: httpx.Request) -> httpx.Response:
        data=json.loads(request.content)
        assert data['store'] is False
        assert data['text']['format']['type']=='json_schema'
        text=json.dumps(dict(action='get_segment_details',segments=[]))
        return httpx.Response(200,json=dict(id='resp_test',object='response',created_at=1,
            model='gpt-6-luna',status='completed',parallel_tool_calls=False,tool_choice='auto',
            tools=[],output=[dict(id='msg_test',type='message',role='assistant',status='completed',
                                   content=[dict(type='output_text',text=text,annotations=[])])]))
    with httpx.Client(transport=httpx.MockTransport(answer)) as transport:
        def fake(model: str,model_provider: str,**options: object) -> ChatOpenAI:
            return ChatOpenAI(model=model,http_client=transport,**options)
        monkeypatch.setattr(h,'init_chat_model',fake)
        assert h.agent('gpt-6-luna','stub')({'company':'예시'}).action=='get_segment_details'


def test_api_requires_explicit_live(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(h,'cohort',lambda *_:[dict(code='009150',company='삼성전기',receipt='1',segments=[])])
    async def fake(args: object) -> list[dict]:
        return [dict(live=args.live,code=args.code)]
    monkeypatch.setattr(h,'run',fake)
    with TestClient(api.app) as client:
        path='/companies/009150'
        assert client.get(path+'/check').json()['live'] is False
        assert client.post(path+'/classify',json={'live':False}).status_code==422
        assert client.post(path+'/classify',json={'live':True}).json()[0]['live'] is True
        assert client.get('/companies/abc/check').status_code==422

