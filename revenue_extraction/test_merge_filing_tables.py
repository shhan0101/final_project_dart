import unittest
from choose_filing_table import payload
from merge_filing_tables import representatives

def group(tid,unit,values,names=('식품','운송'),basis=''):
    rows=[dict(name=n,won=v,cell=f'R{i}C2',label=f'R{i}C1',adj=False)
          for i,(v,n) in enumerate(zip(values,names),1)]
    return dict(table=tid,unit=unit,method='상위 부문',rows=rows,basis=basis,axis='',
                source='XML',fixed=[],gap=sum(values)-10000000,concept='사업부')

class TestMerge(unittest.TestCase):
    def test_order_and_originals(self):
        a=group('T1','백만원',[6000000,4000000])
        b=group('T2','천원',[6020000,3980000])
        c=group('T3','원',[3980020,6019980],('운송부문','식품부문'))
        for seq in ([a,b,c],[c,b,a]):
            log=[]
            kept=representatives(seq,'',log)
            self.assertEqual(kept,[c])
            self.assertIs(kept[0],c)
            self.assertEqual([r['number'] for r in log],[1,1])

    def test_no_merge_for_different_allocations_or_bases(self):
        a=group('T1','백만원',[6000000,4000000])
        for b in [group('T2','원',[6600000,3400000]),
                  group('T2','원',[6000000,4000000],('상품','제품')),
                  group('T2','원',[6000000,4000000],basis='외부 명시')]:
            self.assertEqual(len(representatives([a,b],'',[])),2)
        b=group('T2','원',[6000000,4000000])
        b['rows'][1]['adj']=True
        self.assertEqual(len(representatives([a,b],'',[])),2)

    def test_avoid_duplicate_reentry_and_keep_other_interpretations(self):
        xml='<TABLE><TR><TD>10</TD></TR></TABLE><TABLE><TR><TD>10,000</TD></TR></TABLE>'
        a=group('T1','백만원',[6000000,4000000])
        b=group('T2','천원',[6020000,3980000])
        r=dict(code='test',name='예시',receipt='1',statement=dict(scope='연결',TQA=10000000),candidates=[a,b])
        lookup={};log=[]
        p=payload(r,xml,lookup,log)
        self.assertEqual(list(p['tables']),['T2'])
        self.assertEqual(p['amount_options'],[])
        self.assertEqual(lookup,{1:b})
        self.assertEqual(log[0]['dropped']['table'],'T1')
        r['candidates'].append(group('T1','백만원',[6000000,4000000],('농산물','축산물')))
        p=payload(r,xml)
        self.assertEqual(set(p['tables']),{'T1','T2'})
        self.assertEqual(len(p['options']),2)

    def test_only_disclosed_acronyms(self):
        a=group('T1','백만원',[6000000,4000000],('OD','가전'))
        b=group('T2','원',[6000000,4000000],('Optical Devices','가전'))
        self.assertEqual(len(representatives([a,b],'',[])),2)
        self.assertEqual(representatives([a,b],'OD (Optical Devices)',[]),[b])
