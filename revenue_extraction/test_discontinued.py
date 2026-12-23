import unittest
from discontinued_review import *

class TestDiscontinued(unittest.TestCase):
    def test_note_ytd(self):
        p=dict(won=-73000,scale=1,neg='N',dec='0',table='T1',cell='R3C2')
        raw='<TABLE><TR><TH>구분</TH><TH>당분기</TH><TH>전분기</TH></TR><TR><TD>매출액</TD><TD>180</TD><TD>200</TD></TR><TR><TD>분기순손실</TD><TD>(73)</TD><TD>(73)</TD></TR></TABLE>'
        def test(xml,caption='중단영업 손익 (단위: 천원)'):
            return note_revenue(Table(2,xml,'',caption,''),p)
        self.assertEqual([r['won'] for r in test(raw)],[180000])
        self.assertFalse(test(raw.replace('당분기','3개월')))
        self.assertFalse(test(raw.replace('(73)','(74)')))
        self.assertFalse(test(raw,'일반매출 (단위: 천원)'))
        self.assertEqual(test(raw.replace('180','-'))[0]['won'],0)

    def test_policy(self):
        self.assertFalse(relevant(dict(direct=True,text='기업회계기준서 제1118호에서 중단영업 범주로 분류합니다.')))
        self.assertTrue(relevant(dict(direct=True,text='당분기 사업부문을 매각하여 중단영업으로 표시했습니다.')))

    def test_signed(self):
        f=dict(kind='매출',code='ifrs-full_Revenue',scale=1,dec='0',won=-38,neg='N',
               dims={CONT:'DiscontinuedOperationsMember'},ctx='',pre='중단영업 손익',table='T1',cell='R1C1')
        a=dict(stock='000000',name='예시',receipt='0',sha='test',scope='연결',total=100,selected='T2',
               gap=0,passed=True,applied=[['adjustments','T2:R2C2',-38]],cells=[f],notes=[],probes=[])
        r=reconcile(a)
        self.assertEqual(r['gap'],0)
        self.assertEqual(r['signed'],-38)
        self.assertFalse(r['confirmed'])
        self.assertEqual(classify(dict(f,neg='Y')),'부호 검토')
        a.update(gap=38,passed=False)
        self.assertEqual(reconcile(a)['route'],'검토')
