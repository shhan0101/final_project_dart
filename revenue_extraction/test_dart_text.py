"""DART literal captions must survive both table extraction paths."""
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

from dart_text import clean
from dart_section_mcp import section_text
from detail_pilot import filing


def pair(caption):
    return (f'<TABLE><TR><TD>{caption}</TD><TD>(단위 : 천원)</TD></TR></TABLE>'
            '<TABLE><TR><TH>구분</TH><TH>센서</TH><TH>렌즈</TH></TR>'
            '<TR><TD>매출액</TD><TD>30</TD><TD>70</TD></TR></TABLE>')


class CaptionTests(TestCase):
    def test_literal_escaped_and_structural_markup(self):
        for label in ('<당분기>', '< 전분기 >', '<당반기>', '<전기말>', '<당분기말/당분기>',
                      '<제 7기 3분기>', '<신규 제품>', '<OLED>'):
            with self.subTest(label=label):
                self.assertEqual(clean(f'<TD WIDTH="20"><SPAN>{label}</SPAN></TD>'),label)
                self.assertEqual(clean(label.replace('<','&lt;').replace('>','&gt;')),label)
        self.assertEqual(clean('<TR><TD A="a>b">매출</TD><TD>1,000</TD></TR>'),'매출 1,000')

    def test_fixed_caption_context(self):
        data=(pair('<당분기>')+pair('<전분기>')).encode()
        row=dict(filing_sha=sha256(data).hexdigest(),company='예시',scope='연결',
                 parents=[],currency='KRW',total=100000,precision=1)
        with patch('detail_pilot.original_bytes',return_value=data):
            fixed=filing(row)
        for i,caption in [(2,'<당분기>'),(4,'<전분기>')]:
            self.assertTrue(fixed[i].pre.endswith(caption+' (단위 : 천원)'))
            self.assertEqual(fixed[i-1].grid[0].split()[0],'R1C1='+caption)

    def test_section_tool(self):
        xml=('<SECTION-1><TITLE>II. 사업의 내용</TITLE>'
             '<SECTION-2><TITLE>4. 매출 및 수주상황</TITLE>'
             +pair('<당분기>')+'</SECTION-2></SECTION-1>')
        self.assertIn('<당분기>',section_text(xml,4,'매출및수주상황'))
