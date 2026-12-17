import unittest
from revenue_text_search import find_tables,source
from choose_filing_table import payload,run
from explore_filing_table import amount_table

def block(text):
    return '<TABLE><TR><TD>'+text+'</TD></TR></TABLE>'

class TextSearch(unittest.TestCase):
    def test_amount_without_title(self):
        s=block('123,456(100%)')+block('123456.00')+block('1234567')+block('123456%')
        hits=find_tables(s,123456000000)
        self.assertEqual([h['table'] for h in hits],['T1','T2'])
        self.assertEqual(source(s,hits[0]),block('123,456(100%)'))
        with self.assertRaises(ValueError):
            source(s.replace('123','333'),hits[0])
        self.assertFalse(find_tables(s,0))

    def test_units_rounding_and_nested_table(self):
        s=block('layout'+block('456,790'))+block('456789')+block('4,567.89')
        hits=find_tables(s,456789700000)
        self.assertEqual(len(hits),3)
        self.assertEqual(source(s,hits[0]),block('456,790'))
        self.assertEqual(hits[1]['table'],'T2')
        self.assertEqual(hits[2]['hits'][0]['units'],['억원'])
        self.assertFalse(find_tables('<TABLE WIDTH="456790"></TABLE>',456789700000))

    def test_agent_opens_full_table(self):
        xml='<P>당분기 매출액 (단위: 천대, 백만원)</P><TABLE>'+''.join(
            '<TR><TD>'+name+'</TD><TD>'+val+'</TD></TR>' for name,val in
            [('품목','누적 매출액'),('렌즈','650'),('유리','350'),('총 매출액','1,000(100%)')])+'</TABLE>'
        r=dict(name='예시',receipt='123',code='test',statement=dict(scope='연결',TQA=1000000000),candidates=[])
        p=payload(r,xml)
        self.assertFalse(p['options'])
        self.assertEqual(amount_table(xml,p['amount_options'][0],'연결').unit,'백만원')
        def read(_,packet):
            self.assertIn('R4C2=1,000(100%)',packet['tables']['T1']['grid'])
            return dict(table='T1',rows=[['R2C1','R2C2'],['R3C1','R3C2']],bridge=None)
        result=run(p,{},lambda _:1,xml=xml,search=read)
        self.assertEqual(result.get('source'),'amount_table',result)
        self.assertEqual(result['selected']['amount'],1000000000)
        self.assertIsNone(run(p,{},lambda _:1,xml=xml.replace('650','550'),search=read)['selected'])
