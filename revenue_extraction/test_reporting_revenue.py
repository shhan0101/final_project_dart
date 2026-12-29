"""Synthetic DART-only tests. Run separately because etf_tag_scan installs an audit hook."""
import unittest

from etf_tag_report import company, PERIOD
from table_search50 import Table, reporting_unit, currency_of, SCALES


class ReportingRevenue(unittest.TestCase):
    def test_finance_segments(self):
        from etf_tag_tables import SEG, SC
        from axis828_reconcile import OP
        from revenue_route import finance_segments
        def cell(i, dims, amount):
            return dict(stmt=False,scope='연결',table='T8',cell=f'R3C{i}',ctx=PERIOD+f'_scope{i}',
                        code='ifrs-full_Revenue',won=amount,raw=str(amount),unit='원',dec='0',scale=1,
                        paths=[[('label','수익')],[('h','부문'),('s',f'사업{i}')]],neg='N',
                        dims=dims,head='영업부문',pre='')
        facts=[cell(2,{SC:OP,SEG:'OneMember'},70),cell(3,{SC:OP,SEG:'TwoMember'},40),
               cell(4,{SC:OP},110),cell(5,{SC:'MaterialReconcilingItemsMember'},-10),cell(6,{},100)]
        filing=dict(stock='000001',name='예시',receipt='123',sha='abc',facts=facts)
        result=finance_segments(filing,'연결')
        self.assertEqual(result['route'],'finance')
        self.assertEqual(result['finance_basis'],'segments')
        self.assertEqual([p['krw'] for p in result['parents']],[70,40,-10])
        self.assertEqual(result['total_source']['cell'],'R3C6')
        for change in [dict(won=125),dict(scope='별도'),dict(ctx='PFY2025dTQA_x'),
                       dict(code='ifrs-full_InterestRevenueExpense'),dict(dims={SC:OP})]:
            invalid=dict(filing,facts=facts[:-1]+[dict(facts[-1],**change)])
            self.assertIsNone(finance_segments(invalid,'연결'))

    def setUp(self):
        def item(i,label,code,amount):
            return dict(stmt=True,scope='연결',table='T4',cell=f'R{i}C3',ctx=PERIOD+'_scope',
                        code=code,won=amount,raw=str(amount),unit='원',dec='0',scale=1,
                        paths=[[('label',label)]],neg='N')
        self.sales=item(3,'Ⅰ.영업수익 (주1)','ifrs-full_GrossProfit',100)
        self.cost=item(4,'Ⅱ.일반영업비용','ifrs-full_OperatingExpense',120)
        self.profit=item(5,'영업손실','dart_OperatingIncomeLoss',-20)
        self.rows=[self.sales,self.cost,self.profit]

    def ref(self):
        return company(dict(facts=self.rows))[1]

    def test_operating_identity(self):
        self.assertEqual(self.ref()['won'],100)
        self.cost['won']=-120
        self.assertEqual(self.ref()['won'],100)
        self.profit['won']=-21
        self.assertIsNone(self.ref())

    def test_reporting_prompt(self):
        from revenue_route import reporting_prompt
        base='사업부문별 매출액을 찾는다. 외화 제외.'
        self.assertEqual(reporting_prompt(base,{}),base)
        self.assertEqual(reporting_prompt(base,dict(total_source=dict(code='ifrs-full_GrossProfit'))),base)
        text=reporting_prompt(base,dict(total_source=self.ref(),currency='USD'))
        self.assertIn('영업수익',text)
        self.assertIn('USD',text)
        self.assertNotIn('외화 제외',text)
        self.assertNotIn('매출액',text)

    def test_real_gross_profit_is_not_revenue(self):
        self.sales['paths']=[[('label','매출총이익')]]
        self.assertIsNone(self.ref())

    def test_do_not_join_unrelated_facts(self):
        for change in [dict(table='T7'),dict(cell='R4C2'),dict(ctx='prior'),
                       dict(unit='USD'),dict(neg='Y'),dict(scope='별도')]:
            self.rows[1]=dict(self.cost,**change)
            self.assertIsNone(self.ref())

    def test_explicit_zero(self):
        self.sales['won']=0
        self.profit['won']=-120
        self.assertEqual(self.ref()['won'],0)

    def test_standard_revenue_takes_precedence(self):
        self.rows.append(dict(self.sales,code='ifrs-full_Revenue',won=200))
        self.assertEqual(self.ref()['won'],200)

    def test_same_currency_only(self):
        self.sales.update(code='ifrs-full_Revenue',unit='USD')
        self.rows.extend(dict(self.sales,stmt=False,unit=u) for u in ['원','USD','천 USD','CNY'])
        self.assertEqual([f['unit'] for f in company(dict(facts=self.rows))[2]],['USD','천 USD'])

    def test_reject_mixed_handoff(self):
        from revenue_route import check_handoff
        r=dict(code='000000',receipt='1',filing_sha='test',scope='연결',total=100,
               currency='USD',route='stage1',precision=1)
        row=dict(r,parents=[dict(sources=[dict(unit='원',scale=1)])])
        with self.assertRaisesRegex(ValueError,'currency'):
            check_handoff(row,dict(revenue=r),'')

    def test_caption(self):
        for text,currency,scale in [('USD','USD',1),('천, USD','USD',1000),
                ('Thousand USD, %','USD',1000),('RMB','CNY',1),('천 CNY','CNY',1000),
                ('CNY','CNY',1),('원','KRW',1),('백만원','KRW',1000000)]:
            unit=reporting_unit(Table(1,'<TABLE/>','',f'(단위 : {text})',''))
            self.assertEqual((currency_of(unit),SCALES[unit]),(currency,scale))

    def test_header_must_not_mix_currencies(self):
        raw='<TABLE><TR><TD>USD</TD><TD>USD</TD></TR></TABLE>'
        self.assertEqual(reporting_unit(Table(1,raw,'','','')),'USD')
        self.assertEqual(reporting_unit(Table(1,raw.replace('USD','KRW',1),'','','')),'')
        self.assertEqual(reporting_unit(Table(1,raw,'','(단위: USD, 원)','')),'')
