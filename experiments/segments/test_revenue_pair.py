import unittest
from revenue_pair import enrich
from external_q3 import metric

class TestPairs(unittest.TestCase):
    def entry(self,items):
        def ref(q):return None if q is None else ['cell',q,'label']
        return enrich(dict(unit='원', method='external',parts=[
            dict(amount=e,gross=ref(g),internal=ref(i)) for g,i,e in items]))['parts']
    def test_adjustment(self):
        p=self.entry([(13482203,-1913201,11569002)])[0]
        self.assertEqual((p['internal_raw_won'],p['internal_won']),(-1913201,1913201))
    def test_signed_balancing(self):
        a,b=self.entry([(210632,2811,207821),(9415,-5289,14704)])
        self.assertEqual(b['internal_won'],-5289)
    def test_missing_is_not_zero(self):
        a,b=self.entry([(123,None,123),(123,0,123)])
        self.assertIsNone(a['internal_won'])
        self.assertEqual(b['internal_won'],0)
    def test_conflict(self):
        with self.assertRaises(ValueError):self.entry([(100,30,70),(200,-40,160)])
    def test_metric(self):
        self.assertEqual(metric('내부거래'),'internal')
        self.assertEqual(metric('외부고객 매출'),'external')
        self.assertEqual(metric('1. 매출액'),'gross')
        self.assertEqual(metric('영업이익'),'')
class EventTest(unittest.TestCase):
    def test_policy(self):
        from q3_review import event_hint
        policy = '당분기 주요 회계정책 변경사항 제1118호는 손익계산서에 포함된 모든 수익과 비용을 영업 범주, 투자 범주, 재무 범주, 법인세 범주, 중단영업 범주의 다섯 가지 범주 중 하나로 분류하도록 합니다. 동 기준서는 투자, 재무, 법인세, 중단영업으로 분류되지 않은 모든 수익과 비용을 영업 범주로 분류합니다.'
        self.assertFalse(event_hint(policy))
        self.assertFalse(event_hint('당분기 중 사업을 매각하였으나 중단영업으로 분류하지 않았습니다.'))
        self.assertFalse(event_hint('전기 중 사업을 매각하였으며 중단영업으로 분류하였습니다.'))
        row = '<TR><TD>중단영업이익(손실)</TD><TE ACONTEXT="CFY2026dTQA_1">(243)</TE></TR>'
        self.assertTrue(event_hint(policy + row))
        self.assertFalse(event_hint(row.replace('243','0')))
        self.assertTrue(event_hint('당분기 중 사업을 매각하였으며 중단영업으로 분류하였습니다.'))

if __name__=='__main__':unittest.main()
