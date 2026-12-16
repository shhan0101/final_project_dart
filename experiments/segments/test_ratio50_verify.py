import unittest
from ratio50_verify import within,trade_rows,bridge,inputs,amount
class TestRevenueScope(unittest.TestCase):
    def test_threshold(self):
        self.assertTrue(within(10099,10000))
        self.assertFalse(within(10100,10000))
        self.assertFalse(within(9900,10000))
        self.assertFalse(within(0,0))
    def test_single_export(self):
        t=inputs('010130')[0].tables['T171']
        self.assertEqual(trade_rows(t)[0][2],1338595000000)
        self.assertIn('R11C5',trade_rows(t)[0][3])
    def test_separate(self):
        t=inputs('011930')[0].tables['T17']
        self.assertEqual(trade_rows(t)[0][2],254502000000)
    def test_company_bridge(self):
        f,ps,a,payload=inputs('023810')
        t=f.tables['T46']
        self.assertEqual(bridge(t,a['statement']['TQA'])[1:4],[687657915663,-163986751155,523671164508])
        self.assertIsNone(bridge(t,int(ps[0][7])))
    def test_percent(self):
        t=inputs('271940')[0].tables['T25']
        self.assertEqual(amount(t,'R3C3'),27495000000)
        with self.assertRaises(ValueError):amount(t,'R3C4')
