import unittest
from discover_filing_axes import parse
from segment_axis_rules import alternate_segments
from table_search50 import Table
from extract_selected import Grid

PREFIX='CFY2026dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_ConsolidatedMember'


def filing(axis='ExampleAxis',period='TQA',head='영업부문',deduct=False):
    def row(label,code,amounts):
        values=''
        for m,v in zip(['Alpha','Beta',None],amounts):
            suffix=f'_entity9_{axis}_entity9_{m}OfOperatingSegmentsMember' if m else ''
            ctx=PREFIX.replace('TQA',period)+suffix
            values+=f'<TE ACODE="{code}" ACONTEXT="{ctx}">{v}</TE>'
        return '<TR><TD>'+label+'</TD>'+values+'</TR>'
    body=row('총부문수익','entity9_Item4',[70,40,110])+row('부문간수익','entity9_Item1',[7,3,10]) if deduct else row('매출액','ifrs-full_Revenue',[60,40,100])
    table=f'<TABLE ><TR><TH/><TH COLSPAN="2">{head}</TH><TH>합계</TH></TR><TR><TH/><TH>A</TH><TH>B</TH></TR>{body}</TABLE>'
    return Grid(Table(1,table,'','단위:원',''))


class AxisTest(unittest.TestCase):
    def test_extension_and_legacy_prefix(self):
        _,dims=parse(PREFIX+'_entity1_udf_NOTE_17Axis_full_ifrs-depr_ReserveForCatastropheMember')
        self.assertEqual(dims[-1],('entity1','udf_NOTE_17Axis','full_ifrs-depr','ReserveForCatastropheMember'))
        with self.assertRaises(ValueError):
            parse(PREFIX+'_entity1_UnknownAxis')

    def test_axis_name_is_not_fixed(self):
        st=dict(scope='연결',TQA=100)
        group,=alternate_segments(filing(),st)
        self.assertEqual(len(group[2]['parts']),2)
        for kw in [dict(period='TQQ'),dict(head='서비스'),dict(axis='GeographicalAreasAxis'),
                   dict(axis='ProductsAndServicesAxis')]:
            self.assertFalse(list(alternate_segments(filing(**kw),st)))
        self.assertFalse(list(alternate_segments(filing(),dict(scope='별도',TQA=100))))

    def test_internal_revenue_once(self):
        group,=alternate_segments(filing(deduct=True),dict(scope='연결',TQA=100))
        offset,=group[2]['adjustments']
        self.assertTrue(offset['deduct'])
        self.assertEqual(offset['won'],10)
        self.assertFalse(list(alternate_segments(filing(deduct=True),dict(scope='연결',TQA=110))))
