"""Synthetic disclosure only. Exercise the production parsers in a temporary workspace."""
import csv
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import external_q3
import external_source
import q3_basis_export
import revenue_pair
from code765 import save, sha
from period_gate import statement
from q3_detail import choose
from revenue_rescue import Filing, recover


def disclosure():
    rows = [
        ['사업부문', '총매출액', '내부매출액', '외부매출액'],
        ['가사업부', '7,000', '1,000', '6,000'],
        ['나사업부', '4,500', '500', '4,000'],
        ['합계', '11,500', '1,500', '10,000'],
    ]
    grid = ''.join('<TR>' + ''.join(f'<TD>{v}</TD>' for v in row) + '</TR>' for row in rows)
    return f"""<DOCUMENT>
<TITLE AASSOCNOTE="D-0-2-0-0">사업의 내용</TITLE>
<TITLE AASSOCNOTE="D-0-3-0-0">재무</TITLE>
<TITLE AASSOCNOTE="D-0-3-2-0">연결</TITLE><P>단위: 원</P>
<TABLE A="1"><TR><TD>3개월</TD><TD>누적</TD></TR>
<TR><TD>매출액</TD><TE ACODE="ifrs-full_Revenue" ADECIMAL="0" ACONTEXT="CFY2026dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember">10,000,000,000</TE></TR></TABLE>
<TITLE AASSOCNOTE="D-0-3-3-0">연결 주석</TITLE>
<TITLE>영업부문</TITLE><P>(단위: 백만원)</P><TABLE A="1">{grid}</TABLE>
<TITLE AASSOCNOTE="D-0-3-4-0">별도</TITLE></DOCUMENT>"""


class SegmentPipeline(unittest.TestCase):
    def test_disclosure_to_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'experiments/segments'
            base.mkdir(parents=True)
            xml = Path(tmp) / 'data/dart_xml_20261212/main'
            previous = Path.cwd()
            try:
                os.chdir(base)
                with (
                    patch.object(external_source, 'xml', xml),
                    patch.object(revenue_pair, 'xml', xml),
                    patch('period_gate.DART_XML', xml),
                    patch('table_search50.DART_XML', xml),
                ):
                    self.check_extraction(xml)
            finally:
                os.chdir(previous)

    def check_extraction(self, xml):
        work = Path('work')
        for folder in (work/'output', work/'external/grids', work/'sales_pair', xml/'demo'):
            folder.mkdir(parents=True)
        path = xml/'demo/demo.xml'
        path.write_text(disclosure(), encoding='utf8')

        # Read the statement in won, then locate matching segment cells in millions.
        st = statement('demo', 'demo')
        self.assertEqual(st, {'scope': '연결', 'TQA': 10_000_000_000})
        self.assertEqual(statement('demo','demo',include_precision=True)['precision'],1)
        record = dict(company='demo', receipt='demo', code='demo', sha=sha(path), statement=st)
        filing = Filing('demo', 'demo', extra_revenue=True)
        best = choose(filing, st, recover(record)['options'])
        self.assertEqual((best['table'], best['ref']), ('T2', 'R4C4'))
        self.assertEqual([(r['name'], r['value'], r['krw']) for r in best['rows']], [
            ('가사업부', 'R2C4', 6_000_000_000), ('나사업부', 'R3C4', 4_000_000_000)])

        # Build the same intermediate files the batch worker would hand to the next stage.
        output = work/'output/demo.json'
        save(output, dict(record, **best))
        save(work/'manifest.json', {'demo': sha(output)})
        save(work/'universe.json', {'demo': dict(name='demo', q3='demo')})
        external_source.source((work, 'demo', sha(output)))
        external_q3.run(work, work/'sales_pair/confirmed.json')
        revenue_pair.export(work)
        q3_basis_export.export(work)

        with Path('results/Q3_sales_tables/basis_rows.csv').open(encoding='utf-8-sig') as file:
            rows = list(csv.DictReader(file))
        self.assertEqual([(r['원문항목'], r['판정'], r['선택금액원'], r['총매출원'], r['근거셀']) for r in rows], [
            ('가사업부', '외부 검산', '6000000000', '7000000000', 'R2C4,R2C2,R2C3'),
            ('나사업부', '외부 검산', '4000000000', '4500000000', 'R3C4,R3C2,R3C3')])


if __name__ == '__main__':
    unittest.main()
