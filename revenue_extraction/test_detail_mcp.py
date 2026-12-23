"""Synthetic XML and a local MCP client. No credentials or evaluation data."""
import asyncio, json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from dart_section_mcp import Filing, TOOL
from detail_mcp import DetailLookup, input_mode
from selection_trial50 import pipeline_api_key

XML = """<SECTION-1><TITLE>II. 사업의 내용</TITLE>
<SECTION-2><TITLE>1. 사업의 개요</TITLE>제외1</SECTION-2>
<SECTION-2><TITLE>2. 주요 제품 및 서비스</TITLE><P>제품A</P></SECTION-2>
<SECTION-2><TITLE>3. 원재료 및 생산설비</TITLE>원재료B</SECTION-2>
<SECTION-2><TITLE>4. 매출 및 수주상황</TITLE><TABLE><TR><TD>매출C</TD></TR></TABLE></SECTION-2>
<SECTION-2><TITLE>5. 위험관리</TITLE>제외5</SECTION-2></SECTION-1>"""


class SectionTools(unittest.TestCase):
    def setUp(self):
        self.row = dict(code='000000', receipt='20261111000001', filing_sha=sha256(XML.encode()).hexdigest())
        self.payload = dict(parent=dict(name='동박',table='T1',value='R2C2'),overview='1절',items=[dict(name='전지박')],selected=dict(table=4))

    @patch('detail_mcp.fetch_sections')
    def test_main_b_keeps_supplement_out_of_selection_and_retry(self,fetch):
        self.assertEqual(input_mode({}), 'auto')
        with self.assertRaises(ValueError):
            input_mode({'detail_input':'typo'})
        lookup=DetailLookup(self.row,mode=input_mode({'detail_input':'auto'}))
        request=Mock(side_effect=[dict(tool_calls=[dict(name=TOOL,arguments='{}')]),
                                  dict(output='{"keep":[]}')])
        fetch.return_value=[dict(section=3,text='생산'),dict(section=4,text='매출')]
        self.assertNotIn('추가공시',lookup.selection_input(self.payload))
        lookup.review(request,self.payload,{})
        first,second=request.call_args_list
        self.assertEqual(first.args[0],'detail_affiliation')
        self.assertNotIn('추가공시',first.args[2])
        self.assertEqual(second.args[0],'detail_after_mcp')
        self.assertEqual(second.args[2]['추가공시'],fetch.return_value)
        self.assertNotIn('추가공시',lookup.selection_input(dict(self.payload,재탐색={})))
        fetch.assert_awaited_once()

    def test_section_boundaries_and_no_other_tools(self):
        f = Filing(*self.row.values())
        f.xml = XML
        self.assertEqual(TOOL,'get_business_sections_34')
        parts=f.bundle()['sections']
        self.assertEqual([s['section'] for s in parts],[3,4])
        for item,literal in zip(parts,['원재료B','매출C'],strict=True):
            self.assertIn(literal, item['text'])
            self.assertNotIn('제품A', item['text'])
            self.assertNotIn('제외', item['text'])
        f.xml=XML.replace('4. 매출 및 수주상황','4. 기타')
        self.assertEqual(f.bundle()['sections'][1]['status'],'missing')

    def test_reject_path_hash_and_arguments(self):
        with self.assertRaises(ValueError):
            Filing('../abc',self.row['receipt'],self.row['filing_sha'])
        with TemporaryDirectory() as tmp, patch('dart_section_mcp.DART_XML',Path(tmp)):
            path=Path(tmp)/self.row['code']/(self.row['receipt']+'.xml')
            path.parent.mkdir()
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                Filing(*self.row.values()).bundle()
    def test_mcp_server_contract(self):
        from dart_section_mcp import server
        f=Filing(*self.row.values())
        f.xml=XML
        async def run():
            app=server(f)
            tools=await app.list_tools()
            self.assertEqual({t.name for t in tools},{TOOL})
            for t in tools:
                self.assertTrue(t.annotations.readOnlyHint)
                self.assertFalse(t.inputSchema.get('properties'))
                result=await app.call_tool(t.name,{})
                self.assertEqual(result[1],f.bundle())
        asyncio.run(run())

    @patch('detail_mcp.fetch_sections')
    def test_direct_then_optional_retry(self,fetch):
        lookup=DetailLookup(self.row)
        answer=dict(output='{"keep":[]}')
        request=Mock(return_value=answer)
        lookup.choose(request,'prompt',self.payload,{})
        fetch.assert_not_awaited()
        self.assertNotIn('추가공시',request.call_args.args[2])
        self.assertEqual([t['name'] for t in request.call_args.args[4]],[TOOL])
        fetch.return_value=[dict(section=3,text='생산'),dict(section=4,text='매출')]
        request.side_effect=[dict(tool_calls=[dict(name=TOOL,arguments='{}')]),answer]
        lookup.choose(request,'prompt',self.payload,{})
        fetch.assert_awaited_once_with(self.row)
        self.assertEqual(request.call_args.args[0],'detail_after_mcp')
        self.assertEqual(request.call_args.args[2]['추가공시'],fetch.return_value)
        self.assertEqual(len(request.call_args.args),4)

    @patch('detail_mcp.fetch_sections')
    def test_both_and_retry_cache(self,fetch):
        fetch.return_value=[dict(section=3,text='생산'*1000),dict(section=4,text='매출'*1000)]
        lookup=DetailLookup(self.row)
        answer=dict(output='{"keep":[]}')
        calls=[dict(name=TOOL,arguments='{}')]
        request=Mock(side_effect=[dict(tool_calls=calls),answer,answer,answer])
        for _ in range(2):
            self.assertEqual(lookup.choose(request,'prompt',self.payload,{}),dict(keep=[]))
        fetch.assert_awaited_once_with(self.row)
        self.assertEqual(request.call_count,3)
        for call in request.call_args_list[1:]:
            self.assertEqual(len(call.args),4)
            self.assertEqual(call.args[2]['추가공시'],fetch.return_value)
        lookup.choose(request,'prompt',dict(self.payload,parent=dict(table='T1',value='R9C2')),{})
        self.assertNotIn('추가공시',request.call_args.args[2])

    @patch('detail_mcp.fetch_sections')
    def test_forbidden_lookup(self,fetch):
        for name,args in [('get_products','{}'),('get_production','{}'),(TOOL,'{"receipt":"other"}')]:
            request=Mock(return_value=dict(tool_calls=[dict(name=name,arguments=args)]))
            with self.assertRaises(ValueError):
                DetailLookup(self.row).choose(request,'prompt',self.payload,{})
        fetch.assert_not_awaited()

    @patch('detail_mcp.fetch_sections')
    def test_no_mcp_full_input(self,fetch):
        lookup=DetailLookup(self.row)
        filing=Filing(*self.row.values())
        filing.xml=XML
        with patch('detail_mcp.Filing',return_value=filing):
            for payload in [self.payload,dict(self.payload,재탐색={})]:
                result=lookup.full_input(payload)
                self.assertEqual(result['추가공시'],filing.bundle()['sections'])
                self.assertEqual(result['overview'],'1절')
                self.assertNotIn('추가공시',payload)
        fetch.assert_not_awaited()

    @patch('dotenv.dotenv_values')
    def test_key_choice(self,env):
        env.return_value={'OPENAI_API_KEY':'first','API-KEY2':'second'}
        with patch('sys.argv',['run']):
            self.assertEqual(pipeline_api_key(),'first')
        with patch('sys.argv',['run','--key2']):
            self.assertEqual(pipeline_api_key(),'second')
            del env.return_value['API-KEY2']
            with self.assertRaisesRegex(RuntimeError,'OPENAI_API_KEY2'):
                pipeline_api_key()
