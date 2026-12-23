import unittest
from unittest.mock import Mock,patch
from all_table_candidates import Table
from revenue_route import verify,part,source,route_selection


class BusinessOverview(unittest.TestCase):
    def test_full_overview_including_child_table(self):
        from choose_filing_table import sections
        xml=('<SECTION-2 ACLASS="MANDATORY"><TITLE>1. 사업의 개요</TITLE>'
             '<P>'+'가'*2100+'</P><SECTION-3><TITLE>사업군 현황</TITLE>'
             '<TABLE><TR><TD>신유통</TD><TD>커머스</TD></TR></TABLE>'
             '</SECTION-3><P>개요 끝</P></SECTION-2>'
             '<SECTION-2><TITLE>2. 주요 제품</TITLE>다음 절</SECTION-2>')
        _,overview=sections(xml)
        self.assertIn('커머스',overview)
        self.assertTrue(overview.endswith('개요 끝'))
        self.assertNotIn('다음 절',overview)

    def test_unwrapped_overview(self):
        from choose_filing_table import sections
        body='나'*2200
        self.assertEqual(sections('<TITLE>사업의 개요</TITLE>'+body+'<TITLE>다음</TITLE>다른 내용')[1],body)
        self.assertEqual(sections('<TITLE>다음</TITLE>다른 내용')[1],'')


class RevenueRouting(unittest.TestCase):
    def setUp(self):
        raw=('<TABLE><TR><TH>부문</TH><TH>누적 매출액</TH></TR>'
             '<TR><TD>장비</TD><TD>70</TD></TR><TR><TD>서비스</TD><TD>50</TD></TR>'
             '<TR><TD>중단영업 조정</TD><TD>(20)</TD></TR></TABLE>')
        self.t=Table(1,raw,'','중단영업 포함 (단위: 원)','')
        self.t.grid
        self.row=dict(company='시험',table='T1',raw=raw,total=100,scope='연결')
        self.fact=dict(table='T2',cell='R2C2',won=20,scale=1,unit='원',raw='20',labels='중단영업 수익',role='손익주석')
        self.r=dict(precision=1,discontinued=dict(candidates=[self.fact],notes=[]))
        self.items=[dict(label=f'R{i}C1',value=f'R{i}C2',adjustment=False) for i in [2,3]]

    def decision(self,items):
        from detail_pilot import parent_rows
        parts,gap=parent_rows(self.row,self.t,Mock(return_value=dict(items=items)))
        return dict(parents=parts,gap=gap)

    def attach_note(self):
        self.row.update(code='000000',receipt='0'*14,filing_sha='abc',
            discontinued=dict(stock='000000',receipt='0'*14,filing_sha='abc',scope='연결',
                              total=100,fallback=self.fact,source='T2:R2C2'))

    def test_note_once(self):
        from revenue_route import final_adjustment
        self.attach_note()
        for n in (20,-20):
            self.fact['won']=n
            parts=self.decision(self.items)['parents']
            self.assertEqual([p['krw'] for p in parts],[70,50,-20])
            self.assertEqual(parts[-1]['discontinued_adjustment']['source'],'T2:R2C2')
            self.assertIsNone(final_adjustment(parts,self.row,1))
        self.test_table_adjustment()
        self.row['discontinued']['total']=120
        self.row['total']=120
        self.assertEqual(len(self.decision(self.items)['parents']),2)

    def test_discontinued_once_when_all_details_missing(self):
        from stage3 import evidence,detail_decisions,eligible
        from integration_check import integrate
        from composition import weights
        self.attach_note()
        note=Table(2,'<TABLE><TR><TH>구분</TH><TH>매출액</TH></TR>'
                     '<TR><TD>중단영업</TD><TD>20</TD></TR></TABLE>','','(단위: 원)','')
        note.unit='원'
        parents=self.decision(self.items)['parents']
        x=dict(self.row,parents=parents,checked=True,level='SEGMENT',details=[],basis={},calls=[],
               affiliate=dict(rows=[dict(ref='T999:R1C1')]))
        self.assertTrue(eligible(x))
        with patch('stage3.filing',return_value={1:self.t,2:note}):
            data=evidence(x,None)
        self.assertEqual(data['rows'],{})
        decisions=detail_decisions(data)
        result=integrate(x,data,decisions)
        self.assertEqual((result['total'],result['elimination'],result['gap']),(100,-20,0))
        self.assertEqual([g['parts'][0]['label'] for g in weights(result,decisions)['groups']],['사업부 유지']*2)
        data['bridge']=dict(rows=[dict(id=s,external=n,gross=g,signed_internal=n-g,unit_won=1)
                                  for s,n,g in [('S1',60,70),('S2',40,50)]])
        net=integrate(x,data,decisions)
        self.assertEqual((net['total'],net['elimination'],net['gap']),(100,0,0))

    def test_note_rejects_wrong_amount_cell_or_scope(self):
        self.attach_note()
        for table,n in [('T2',10),('T1',20)]:
            self.fact.update(table=table,won=n)
            with self.assertRaises(ValueError):
                self.decision(self.items)
        self.row['discontinued']['scope']='별도'
        with self.assertRaisesRegex(ValueError,'범위'):
            self.decision(self.items)

    def test_product_note(self):
        from product_recovery import select_cells
        self.attach_note()
        x=dict(self.row,level='PRODUCT',final_table='T1',final_raw=self.t.raw)
        ask=Mock(return_value=dict(items=[dict(i,segment='') for i in self.items]))
        projection,parts=select_cells(x,self.t,'',ask)
        self.assertEqual([p['krw'] for p in parts],[70,50,-20])
        self.assertEqual(projection[0][-1][2],'T2:R2C2')

    def test_table_adjustment(self):
        d=self.decision(self.items+[dict(label='R4C1',value='R4C2',adjustment=True)])
        self.assertEqual(d['gap'],0)
        self.assertTrue(d['parents'][-1]['adjustment'])
        self.assertEqual(d['parents'][-1]['krw'],-20)

    def test_product_fallback_with_adjustment(self):
        from product_recovery import recover_product
        x=dict(self.row,initial='PRODUCT',level='PRODUCT',trace=[],route='stage1',
               final_table='T1',final_raw=self.t.raw)
        items=[dict(i,segment='') for i in self.items]
        items.append(dict(segment='',label='R4C1',value='R4C2',adjustment=True))
        ask=Mock(return_value=dict(items=items))
        with patch('product_recovery.filing',return_value={1:self.t}):
            recover_product(x,dict(payload=dict(options=[],overview='')),self.t.raw,ask)
        ask.assert_called_once()
        self.assertEqual((x['product_method'],x['product_gap']),('cells',0))
        self.assertEqual([r[1] for r in x['projection'][0]],[70,50,-20])

    def test_product_fallback_rejects_duplicate_or_gap(self):
        from product_recovery import select_cells
        x=dict(self.row,level='PRODUCT',final_table='T1',final_raw=self.t.raw)
        items=[dict(i,segment='') for i in self.items]
        for rows,reason in [(items,'검산 실패'),(items+items,'duplicate')]:
            ask=Mock(return_value=dict(items=rows))
            with self.assertRaisesRegex(ValueError,reason):
                select_cells(x,self.t,'',ask)
            ask.assert_called_once()

    def test_no_external_deduction(self):
        with self.assertRaisesRegex(ValueError,'parent sum'):
            self.decision(self.items)

    def test_missing_or_wrong(self):
        with self.assertRaises(ValueError):self.decision([])
        with self.assertRaises(ValueError):self.decision(self.items[:1])

    def test_already_net(self):
        self.row['total']=120
        self.assertEqual(self.decision(self.items)['gap'],0)

    def test_duplicate(self):
        p=part('사업',[source(self.fact)])
        with self.assertRaises(ValueError):verify([p,p],40,1)

    def test_stage1_handoff(self):
        row=dict(self.row,code='000000',receipt='0'*14,filing_sha='test')
        route=dict(row,**self.r,route='stage1',candidate_tables=['T1'])
        public={'기업 정보':[], '사업의 개요':'', '표':[]}
        ask=Mock(side_effect=[1,1])
        with patch('detail_pilot.filing',return_value={1:self.t}), patch(
                'detail_pilot.original_bytes',return_value=self.t.raw.encode()):
            result=route_selection(row,route,public,{},ask,'select')
        self.assertEqual(result['next_step'],'detail',result.get('reason'))
        self.assertEqual(result['discontinued'],self.r['discontinued'])
        self.assertEqual(ask.call_count,2)
        self.assertFalse(result['checked'])
        for key in ('parents','gap','level','unverified_parents'):
            self.assertNotIn(key,result)


    def test_cells_only_after_segment_classification(self):
        import batch33_detail as batch
        from pathlib import Path
        for route,level,extract in [('stage1','PRODUCT',False),('stage1','SEGMENT_PRODUCT',False),
                                    ('stage1','SEGMENT',True),('stage2','SEGMENT',False),
                                    ('stage2','OTHER',True),('stage1','OTHER',True),
                                    ('stage2','RETAIN',False),('stage1','RETAIN',True)]:
            with self.subTest(route=route,level=level):
                direct=route=='stage2'
                row=dict(self.row,code='000000',receipt='0'*14,filing_sha='test',route=route,
                         next_step='detail',status='kept',calls=[],checked=direct,discontinued={})
                packet=dict(payload=dict(overview='사업의 개요'),revenue=dict(row,currency='KRW',precision=1000),
                            tags=dict(detail_checks=[]))
                cohort=dict(cohort=[row],revenue_route='v3')
                result=dict(initial=level,level='SEGMENT' if level=='OTHER' else level)
                if level=='RETAIN':
                    result.update(initial='OTHER',level='SEGMENT',retained_original=True)
                events=[]
                def classify(*args):
                    events.append('classify')
                    return result
                def extract_cells(*args):
                    events.append('cells')
                    return [],0
                with patch.multiple(batch,folder=Mock(return_value=Path('.')),
                        one=Mock(side_effect=[cohort,dict(results=[row]),[packet]]),
                        save=Mock(return_value=Path('offline.json')),
                        original_bytes=Mock(return_value=self.t.raw.encode()),
                        check_handoff=Mock(return_value=([],0)),classify_verified=classify,
                        filing=Mock(return_value={1:self.t}),parent_rows=extract_cells,recover_product=Mock(),
                        basis_search=Mock(return_value={}),
                        reconcile=Mock()),patch.object(batch.trial,'LIVE',False):
                    batch.main()
                    saved=batch.save.call_args.args[2]['results'][0]
                    self.assertEqual(saved['precision'],1000)
                    self.assertEqual(saved['errors'],[])
                    self.assertEqual(batch.recover_product.call_count,int(level in ('PRODUCT','SEGMENT_PRODUCT')))
                    self.assertEqual(batch.check_handoff.call_count,int(direct))
                    self.assertEqual(events,['classify','cells'] if extract else ['classify'])
                    self.assertEqual(saved['checked'],direct or extract)


class VerifiedClassification(unittest.TestCase):
    def setUp(self):
        self.raw='<TABLE><TR><TD>사업부 매출</TD><TD>12345</TD></TR></TABLE>'
        self.row=dict(code='000000',company='시험',scope='연결',table='T1',raw=self.raw)
        self.packet=dict(payload=dict(overview='',options=[],amount_options=[]),
                         revenue=dict(scope='연결',route='stage2'))

    def classify(self,xml,ask):
        from batch33_detail import classify_verified
        return classify_verified(self.row,self.packet,xml,ask)

    def test_stage1_other_reuses_candidates(self):
        self.packet['revenue'].update(route='stage1',candidate_tables=['T1','T2'])
        self.row.update(route='stage1')
        alt=self.raw.replace('사업부','제품별')
        ask=Mock(side_effect=[dict(level='OTHER'),dict(number=2),dict(level='PRODUCT')])
        with patch('batch33_detail.etf_candidates') as search:
            result=self.classify(self.raw+alt,ask)
            search.assert_not_called()
        self.assertEqual((result['initial'],result['level'],result['final_table']),('OTHER','PRODUCT','T2'))
        self.assertTrue(result['forced_classification'])
        self.assertNotIn('OTHER',ask.call_args.args[2]['properties']['level']['enum'])
        self.assertEqual(self.packet['revenue']['candidate_tables'],['T1','T2'])

    def test_only_other_builds_candidates(self):
        with patch('batch33_detail.etf_candidates') as search:
            for level in ('SEGMENT','PRODUCT','SEGMENT_PRODUCT'):
                ask=Mock(return_value=dict(level=level))
                result=self.classify(self.raw,ask)
                ask.assert_called_once()
                self.assertEqual(result['level'],level)
                self.assertEqual(result['final_raw'],self.raw)
                self.assertNotIn('12345',str(ask.call_args.args[1]['표']))
            search.assert_not_called()

    def test_lazy_search_reclassifies_another_table(self):
        alt=self.raw.replace('사업부','제품별')
        xml=self.raw+alt
        ask=Mock(side_effect=[dict(level='OTHER'),dict(number=2),dict(level='SEGMENT_PRODUCT')])
        with patch('batch33_detail.etf_candidates',return_value=self.candidates(2)) as search:
            result=self.classify(xml,ask)
            search.assert_called_once()
        self.assertEqual(ask.call_args_list[1].args[2]['properties']['number']['enum'],[2])
        self.assertEqual((result['initial'],result['level']),('OTHER','SEGMENT_PRODUCT'))
        self.assertEqual((result['final_table'],result['final_raw']),('T2',alt))
        self.assertEqual(self.packet['payload']['options'],[])

    def candidates(self,count):
        return dict(payload=dict(options=[dict(table=f'T{i+1}') for i in range(count)],amount_options=[]))

    def test_nested_amount_candidate(self):
        from hashlib import sha256
        nested=self.raw.replace('사업부','중첩제품')
        xml=self.raw+'<TABLE><TR><TD>'+nested+'</TD></TR></TABLE>'
        start=xml.index(nested)
        item=dict(table=f'N{start}',start=start,end=start+len(nested),sha=sha256(nested.encode()).hexdigest())
        packet=self.candidates(1)
        packet['payload']['amount_options']=[item]
        ask=Mock(side_effect=[dict(level='OTHER'),dict(number=3),dict(level='PRODUCT')])
        with patch('batch33_detail.etf_candidates',return_value=packet):
            result=self.classify(xml,ask)
        self.assertEqual((result['final_table'],result['final_raw']),(item['table'],nested))

    def test_empty_and_exhausted_candidates(self):
        ask=Mock(side_effect=[dict(level='OTHER'),dict(level='SEGMENT')])
        with patch('batch33_detail.etf_candidates',return_value=self.candidates(0)):
            retained=self.classify(self.raw,ask)
        self.assertEqual((retained['trace'],retained['level'],retained['final_raw']),([], 'SEGMENT',self.raw))
        self.assertTrue(retained['retained_original'])
        self.assertNotIn('OTHER',ask.call_args.args[2]['properties']['level']['enum'])
        self.assertEqual(ask.call_count,2)
        xml=self.raw+''.join(self.raw.replace('12345',str(i)) for i in range(2,5))
        ask=Mock(side_effect=[dict(level='OTHER'),dict(number=2),dict(level='OTHER'),
                             dict(number=3),dict(level='PRODUCT')])
        with patch('batch33_detail.etf_candidates',return_value=self.candidates(4)):
            result=self.classify(xml,ask)
        self.assertEqual((result['level'],result['forced_table'],result['final_table']),('PRODUCT','T3','T3'))
        self.assertNotIn('OTHER',ask.call_args.args[2]['properties']['level']['enum'])
        self.assertIn('OTHER',ask.call_args_list[2].args[2]['properties']['level']['enum'])
        self.assertEqual(len(result['trace']),2)
        self.assertEqual(ask.call_args_list[3].args[2]['properties']['number']['enum'],[3,4])

    def test_reject_changed_source(self):
        ask=Mock()
        with self.assertRaises(ValueError):
            self.classify(self.raw.replace('12345','99999'),ask)
        ask.assert_not_called()

    def test_shared_scan_and_lazy_direct_route(self):
        from revenue_route import etf_packet
        r=dict(code='000000',company='시험',scope='연결',receipt='0'*14,
               filing_sha='hash',total=12345,route='stage2')
        ids=['T'+str(i) for i in range(1,16)]
        payload=dict(options=[dict(table=t) for t in ids[:-1]],
                     amount_options=[dict(table='T1'),dict(table='T15')])
        with patch('detail_pilot.original_bytes',return_value=self.raw.encode()), \
             patch('stage1.scan') as scan,patch('stage1.trial.prepare',return_value=dict(payload=payload)):
            direct=etf_packet(r)
            scan.assert_not_called()
            xml=self.raw+''.join(self.raw.replace('12345',str(i)) for i in range(2,16))
            ask=Mock(side_effect=[dict(level='OTHER'),dict(number=15),dict(level='PRODUCT')])
            from batch33_detail import classify_verified
            result=classify_verified(self.row,direct,xml,ask)
            self.assertEqual(result['final_table'],'T15')
            scan.assert_called_once_with(('ETF','000000','시험','0'*14,'hash',dict(scope='연결',TQA=12345)))
            fallback=etf_packet(dict(r,route='stage1',candidate_tables=['T99']))
            self.assertEqual(scan.call_count,2)
            self.assertEqual(fallback['payload'],payload)
            self.assertEqual(fallback['revenue']['candidate_tables'],[])
