from unittest import TestCase
from unittest.mock import patch

from detail_pilot import Table, Grid, amount
from report_period import make
from revenue_period import period_matches


def sample(header, pre=''):
    raw = ('<TABLE><TR><TH>구분</TH>' + ''.join(f'<TH>{h}</TH>' for h in header)
           + '</TR><TR><TD>전기전자</TD>' + '<TD>100</TD>'*len(header) + '</TR></TABLE>')
    t = Table(1, raw, '', pre, '')
    t.unit = '천원'
    return t, Grid(t)


class RevenuePeriodTests(TestCase):
    def test_nearest_caption_only(self):
        with patch('detail_pilot.PERIOD_SPEC', make(2026,'Q3')):
            t, _ = sample(['매출액'], '<전분기> 120 <당분기> (단위 : 천원)')
            self.assertEqual(amount(t,'R2C2'), 100000)
            t.pre = '<당분기> 100 <전분기> (단위 : 천원)'
            with self.assertRaisesRegex(ValueError, 'period'):
                amount(t,'R2C2')

    def test_comparison_columns(self):
        t,g = sample(['당분기 3개월','당분기 누적','전분기 누적'], '<당분기 및 전분기>')
        for kind, expected in [('Q1',[True,True,False]), ('Q3',[False,True,False])]:
            self.assertEqual([period_matches(t,g,f'R2C{i}',make(2026,kind))
                              for i in range(2,5)], expected)

    def test_calendar_periods(self):
        for kind, good, bad in [
            ('Q1','2026년 1분기','2025년 1분기'),
            ('H1','당반기','3개월'),
            ('Q3','2026.01.01~2026.09.30','2026.07.01~2026.09.30'),
            ('Q3','1~9월','7~9월'),
            ('Q3','2026년 9월 누적','2026년 6월 누적'),
            ('FY','2026년 연간','당반기'),
        ]:
            with self.subTest(kind=kind,good=good):
                t,g = sample([good,bad])
                self.assertTrue(period_matches(t,g,'R2C2',make(2026,kind)))
                self.assertFalse(period_matches(t,g,'R2C3',make(2026,kind)))

    def test_context_priority(self):
        t,g = sample(['당분기 누적'], '<전분기>')
        for ctx, expected in [('CFY2026dTQA_Sales',True),('CFY2026dTQQ',False),
                              ('CFY2026dTQAX',False),('PFY2025dTQA',False)]:
            t.meta['R2C2']['ACONTEXT'] = ctx
            self.assertEqual(period_matches(t,g,'R2C2',make(2026,'Q3')),expected)
