import json
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from detail_mcp import TOOLS
from extraction_llm import decide, extraction_model


class TestExtractionModel(unittest.TestCase):
    def send(self, output, tools=None, status="completed"):
        def respond(request):
            self.assertEqual(request.url.path, "/v1/responses")
            self.body = json.loads(request.content)
            return httpx.Response(200, json=dict(
                id="resp_test", object="response", model="gpt-6-luna", created_at=1,
                status=status, output=output, usage=dict(
                    input_tokens=40, output_tokens=10, total_tokens=50,
                    input_tokens_details=dict(cached_tokens=20),
                    output_tokens_details=dict(reasoning_tokens=6))))

        with httpx.Client(transport=httpx.MockTransport(respond)) as client:
            model = extraction_model("gpt-6-luna", "fake", 90, http_client=client,
                                     base_url="https://example.invalid/v1")
            return decide(model, "선택", {"표": 1}, {"type": "object"},
                          "decision" if tools else "pick", 2600 if tools else 1000, tools)

    def test_selection(self):
        result = self.send([dict(type="message", id="msg_1", role="assistant", status="completed",
                                 content=[dict(type="output_text", text='{"number":1}', annotations=[])])])
        self.assertEqual(result["output"], '{"number":1}')
        self.assertEqual(result["id"], "resp_test")
        self.assertEqual(result["usage"]["input_tokens_details"]["cached_tokens"], 20)
        self.assertEqual(result["usage"]["output_tokens_details"]["reasoning_tokens"], 6)
        self.assertEqual(self.body["instructions"], "선택")
        self.assertEqual(self.body["max_output_tokens"], 1000)
        self.assertTrue(self.body["text"]["format"]["strict"])
        self.assertFalse(self.body["store"])
        self.assertNotIn("tools", self.body)

    def test_lookup(self):
        call = dict(name=TOOLS[0]["name"], call_id="call_1", arguments="{}")
        result = self.send([dict(type="function_call", id="fc_1", **call)], TOOLS)
        self.assertEqual(result["tool_calls"], [call])
        self.assertEqual(self.body["tools"], TOOLS)
        self.assertFalse(self.body["parallel_tool_calls"])
        self.assertEqual(self.body["max_output_tokens"], 2600)

    def test_incomplete(self):
        self.assertEqual(self.send([], status="incomplete")["status"], "incomplete")

    def test_live_stages_with_synthetic_filing(self):
        import batch33_detail as detail
        import random30
        from test_detail_mcp import XML
        from dart_section_mcp import Filing

        def table(label):
            return f'<P>(단위 : 원)</P><TABLE><TR><TD>{label}</TD><TD>100</TD></TR></TABLE>'

        xml = XML.replace('<TABLE><TR><TD>매출C</TD></TR></TABLE>', table('가전사업부') + table('냉장고'))
        code, receipt = '000000', '20261111000001'
        digest = sha256(xml.encode()).hexdigest()
        revenue = dict(code=code, receipt=receipt, filing_sha=digest, scope='연결', total=100,
                       route='stage1', currency='KRW', discontinued={})
        payload = dict(code=code, receipt=receipt, scope='연결', total_won=100, company='예시',
                       period='CFY2026dTQA', overview='제품 매출', options=[dict(table='T1')], amount_options=[])
        packets = [dict(payload=payload, market='ETF', sha=digest, revenue=revenue, tags=dict(detail_checks=[]))]
        cell = dict(label='R1C1', value='R1C2')
        replies = iter([dict(number=1), dict(number=1), dict(level='SEGMENT'),
                        dict(items=[dict(**cell, adjustment=False)]),
                        dict(table=2, items=[cell], reason='제품'), None,
                        dict(keep=['R1C2'], reason='공시 확인')])
        requests = []

        def respond(request):
            requests.append(json.loads(request.content))
            reply = next(replies)
            if reply is None:
                item = dict(type='function_call', id='fc_1', call_id='call_1',
                            name=TOOLS[0]['name'], arguments='{}')
            else:
                item = dict(type='message', id='msg_1', role='assistant', status='completed',
                            content=[dict(type='output_text', text=json.dumps(reply), annotations=[])])
            return httpx.Response(200, json=dict(id='resp_test', object='response', created_at=1,
                model='gpt-6-luna', status='completed', output=[item], usage=dict(
                    input_tokens=40, output_tokens=10, total_tokens=50,
                    input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

        with TemporaryDirectory() as tmp, httpx.Client(transport=httpx.MockTransport(respond)) as http:
            dest = Path(tmp)
            (dest/code).mkdir()
            (dest/code/(receipt+'.xml')).write_bytes(xml.encode())
            detail.save(dest, 'packets', packets)
            detail.save(dest, 'cohort', dict(cohort=[dict(code=code)], revenue_route='v4', retry_other_percent=30))
            def model(*args):
                return extraction_model(*args, http_client=http, base_url='https://example.invalid/v1')
            filing = Filing(code, receipt, digest)
            filing.xml = xml
            with (patch('table_only_preview.ROOT', dest), patch('detail_pilot.ROOT', dest),
                  patch.object(detail, 'folder', return_value=dest), patch.object(detail.trial, 'LIVE', True),
                  patch.object(detail.trial, 'pipeline_api_key', return_value='fake'),
                  patch('extraction_llm.extraction_model', side_effect=model),
                  patch('detail_pilot.candidates', return_value=[dict(table=2, heading='제품', amount_roles=[],
                        rows=['R1C1=냉장고 R1C2=100'])]),
                  patch('detail_mcp.fetch_sections', return_value=filing.bundle()['sections']) as fetch):
                rows = random30.run(dest, packets)
                self.assertTrue(rows[0]['state']['verified'])
                detail.main()
                result = detail.one(next(dest.glob('config-*/')), 'frozen')['results'][0]
                self.assertEqual(result['errors'], [])
                self.assertEqual(result['details'][0]['status'], '일치', result['details'])
                self.assertEqual([c['role'] for c in result['calls']],
                                 ['classify','parent','detail','detail_affiliation','detail_after_mcp'])
                fetch.assert_awaited_once()
                self.assertEqual(len(requests), 7)
                self.assertEqual(requests[-2]['tools'], TOOLS)
                self.assertIn('원재료B', str(requests[-1]['input']))
