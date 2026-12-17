import unittest
from all_table_candidates import inspect, Table, Counter
from segment_shortlist import review

def check(raw):
    t=Table(1,raw,'','사업부별 매출액 (단위: 원)','')
    return inspect(t,{'TQA':10000,'scope':'연결'},Counter())

class TestCandidates(unittest.TestCase):
    def test_unknown_text_column_without_total(self):
        gs=check('<TABLE><TR><TH>업태</TH><TH>판매 라인</TH><TH>사용처</TH><TH>당기매출</TH></TR>'
                 '<TR><TD>제품</TD><TD>소재A</TD><TD>차량</TD><TD>6000</TD></TR>'
                 '<TR><TD>상품</TD><TD>소재B</TD><TD>건축</TD><TD>4000</TD></TR></TABLE>')
        variants={tuple(r['name'] for r in g['rows']) for g in gs}
        self.assertIn(('소재A','소재B'),variants)
        self.assertIn(('차량','건축'),variants)
        self.assertTrue(all(g['amount']==10000 for g in gs))

    def test_product_column_between_type_and_footnote(self):
        gs=check('<TABLE><TR><TH>사업부문</TH><TH>매출유형</TH><TH>품 목</TH><TH>구체적 용도</TH><TH>매출액</TH></TR>'
                 '<TR><TD ROWSPAN="2">금속사업</TD><TD>제품</TD><TD>봉강</TD><TD>주1)</TD><TD>6000</TD></TR>'
                 '<TR><TD>상품</TD><TD>강판</TD><TD>주2)</TD><TD>4000</TD></TR>'
                 '<TR><TD COLSPAN="4">합계</TD><TD>10000</TD></TR></TABLE>')
        labels={g['method']:[r['name'] for r in g['rows']] for g in gs}
        self.assertEqual(labels['품목 열'],['봉강','강판'])
        self.assertEqual(labels['매출유형 열'],['제품','상품'])
        self.assertFalse(any('주1)' in ns for ns in labels.values()))

    def test_horizontal_shared_headers(self):
        gs=check('<TABLE><TR><TH COLSPAN="3">(단위 : 원)</TH></TR>'
                 '<TR><TH>구분</TH><TH COLSPAN="2">연결회사</TH></TR>'
                 '<TR><TH>사업부문</TH><TH>철강</TH><TH>섬유</TH></TR>'
                 '<TR><TD>외부매출액</TD><TD>6000</TD><TD>4000</TD></TR></TABLE>')
        g=next(a for a in gs if a['method']=='행 전체')
        self.assertEqual([(x['name'],x['label']) for x in g['rows']],[('철강','R3C2'),('섬유','R3C3')])

    def test_vertical_shared_column_and_partial_parent(self):
        gs=check('<TABLE><TR><TH>회사</TH><TH>사업부문</TH><TH>품목</TH><TH>매출액</TH></TR>'
                 '<TR><TD ROWSPAN="3">연결회사</TD><TD ROWSPAN="2">철강</TD><TD>선재</TD><TD>3000</TD></TR>'
                 '<TR><TD>강판</TD><TD>3000</TD></TR>'
                 '<TR><TD>섬유</TD><TD>로프</TD><TD>4000</TD></TR></TABLE>')
        g=next(a for a in gs if a['method']=='열 전체')
        self.assertEqual([x['name'] for x in g['rows']],['철강','철강','섬유'])

    def test_no_total(self):
        gs=check('<TABLE><TR><TH>사업부</TH><TH>당분기 매출액</TH></TR>'
                 '<TR><TD>전력사업</TD><TD>6000</TD></TR><TR><TD>기계사업</TD><TD>4000</TD></TR></TABLE>')
        self.assertTrue(any(review(g)=='우선 검토' and not g['anchor'] for g in gs))

    def test_two_dimensions_and_scope(self):
        def facts(scope,period):
            ctx=period+'_ifrs-full_ConsolidatedAndSeparateFinancialStatementsAxis_ifrs-full_'+scope
            ctx+='_entity123_NewDivisionAxis_entity123_{}Member_ifrs-full_GeographicalAreasAxis_dart_KRMember'
            return '<TABLE><TR><TH>사업부문</TH><TH>가사업</TH><TH>나사업</TH></TR><TR><TD>매출액</TD>'+''.join(
              f'<TE ACODE="entity123_Sales" ACONTEXT="{ctx.format(m)}">{v}</TE>'
              for m,v in [('A',6000),('B',4000)])+'</TR></TABLE>'
        a=check(facts('ConsolidatedMember','CFY2026dTQA'))
        self.assertEqual(a[0]['axis'],'entity123_NewDivisionAxis')
        self.assertTrue(a[0]['fixed'])
        self.assertFalse(check(facts('SeparateMember','CFY2026dTQA')))
        self.assertFalse(check(facts('ConsolidatedMember','PFY2025dTQA')))

    def test_no_arbitrary_subset(self):
        self.assertFalse(check('<TABLE><TR><TD>영업수익</TD><TD>6000</TD><TD>4000</TD><TD>3000</TD></TR></TABLE>'))

    def test_geography(self):
        gs=check('<TABLE><TR><TH>지역별</TH><TH>매출액</TH></TR><TR><TD>국내</TD><TD>6000</TD></TR><TR><TD>해외</TD><TD>4000</TD></TR></TABLE>')
        self.assertTrue(gs)
        self.assertFalse(any(review(g)=='우선 검토' for g in gs))
