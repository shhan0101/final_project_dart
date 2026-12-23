import unittest

from tagged_segments import inspect_tags, choose_tagged


def fixture():
    def cell(member, amount):
        ctx = ('CFY2026dTQA_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis'
               '_ifrs-full_ConsolidatedMember_ifrs-full_SegmentsAxis_entity1_' + member)
        return f'<TE ACODE="ifrs-full_Revenue" ADECIMAL="0" ACONTEXT="{ctx}">{amount}</TE>'
    return ('<P>영업부문 (단위 : 원)</P><TABLE><TR><TH>구분</TH><TH>가사업</TH><TH>나사업</TH></TR>'
            '<TR><TD>매출액</TD>' + cell('AlphaMember', 60) + cell('BetaMember', 40) + '</TR></TABLE>')


class TaggedTests(unittest.TestCase):
    def test_route(self):
        xml = fixture()
        tags = inspect_tags(xml, '연결', 100)
        route = choose_tagged({'tags':tags}, {1:('T1', xml, [])}, {})
        self.assertEqual(route['status'], 'xbrl')
        self.assertEqual([x['krw'] for x in route['tagged']['items']], [60,40])
        self.assertIsNone(choose_tagged({'tags':tags}, {}, {}))
        self.assertIsNone(choose_tagged({}, {}, {}))

    def test_fallback(self):
        xml = fixture()
        for old, new in [('TQA','TQQ'), ('ConsolidatedMember','SeparateMember'),
                         ('BetaMember','AlphaMember'), ('영업부문','영업부문 품목별'),
                         ('Revenue','CostOfSales'), ('ADECIMAL="0"', 'ADECIMAL="-3"'),
                         ('>60<','>80<'), ('SegmentsAxis','ProductsAndServicesAxis')]:
            with self.subTest(new=new):
                self.assertFalse(inspect_tags(xml.replace(old,new), '연결', 100)['candidates'])
        tags = inspect_tags(xml+xml, '연결', 100)
        self.assertIsNone(choose_tagged({'tags':tags}, {1:('T1', xml, [])}, {}))
        products = inspect_tags(xml.replace('SegmentsAxis','ProductsAndServicesAxis'), '연결', 100)
        self.assertEqual(len(products['detail_facts']), 2)
        self.assertEqual(products['detail_checks'], [])
