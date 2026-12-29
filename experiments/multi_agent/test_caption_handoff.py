"""DART literal captions must survive both table extraction paths."""
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

from detail_pilot import filing
from report_period import make
from .revenue_supervisor import Session, check_group
from .table_catalog import TableCatalog


def pair(caption):
    return (f'<TABLE><TR><TD>{caption}</TD><TD>(단위 : 천원)</TD></TR></TABLE>'
            '<TABLE><TR><TH>구분</TH><TH>센서</TH><TH>렌즈</TH></TR>'
            '<TR><TD>매출액</TD><TD>30</TD><TD>70</TD></TR></TABLE>')


class CaptionTests(TestCase):
    def test_fixed_and_agent_paths(self):
        data=(pair('<당분기>')+pair('<전분기>')).encode()
        row=dict(filing_sha=sha256(data).hexdigest(),company='예시',scope='연결',
                 parents=[],currency='KRW',total=100000,precision=1)
        with patch('detail_pilot.original_bytes',return_value=data):
            fixed=filing(row)
        with patch(__package__+'.revenue_supervisor.original_bytes',return_value=data):
            agent=Session(row,None,{},None)
        for i,caption in [(2,'<당분기>'),(4,'<전분기>')]:
            tid=f'T{i}'
            self.assertTrue(fixed[i].pre.endswith(caption+' (단위 : 천원)'))
            self.assertEqual(fixed[i-1].grid[0].split()[0],'R1C1='+caption)
            view=agent.view(tid)
            self.assertEqual(view['before'],caption+' (단위 : 천원)')
            self.assertEqual(view['unit'],'천원')
            self.assertEqual(view['rows'],fixed[i].grid)
            self.assertEqual(agent.catalog.read_context(tid)['unit_source'],f'T{i-1}')
            group=dict(table=tid,parent='ALL',level='SEGMENT',reason='test',
                       items=[dict(label=f'R1C{j}',value=f'R2C{j}',adjustment=False) for j in (2,3)])
            with patch(__package__+'.revenue_supervisor.SPEC',make(2026,'Q3')):
                if i==2:
                    self.assertEqual(check_group(row,[],agent.catalog,agent.seen,group)['gap'],0)
                else:
                    with self.assertRaisesRegex(ValueError,'no current period'):
                        check_group(row,[],agent.catalog,agent.seen,group)

    def test_heading_only_and_no_leak_to_next_table(self):
        data=('<TABLE><TR><TD>&lt;당반기&gt;</TD></TR></TABLE>'
              '<TABLE><TR><TD>매출</TD></TR></TABLE>'
              '<TABLE><TR><TD>재고</TD></TR></TABLE>').encode()
        cat=TableCatalog(data,sha256(data).hexdigest())
        self.assertEqual(cat.read_context('T2')['before'],'<당반기>')
        self.assertEqual(cat.read_context('T3')['before'],'')
