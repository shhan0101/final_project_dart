"""Synthetic isolated sessions, no network or evaluation data."""
from unittest import TestCase
from unittest.mock import patch
from hashlib import sha256

from .revenue_supervisor import Session, finalize, check_group
from .table_catalog import TableCatalog
from report_period import make
from .revenue_supervisor import Grid, current_column, combined_groups


class PeriodAndGroupTests(TestCase):
    def valid(self, header, period='Q3', sub='', caption='', whole=False):
        raw=(f'<P>{caption}</P><TABLE><TR><TH>품목</TH><TH COLSPAN="2">{header}</TH></TR>'
             f'<TR><TD></TD><TD>{sub}</TD><TD>누적</TD></TR>'
             '<TR><TD>센서</TD><TD>10</TD><TD>30</TD></TR></TABLE>').encode()
        t=TableCatalog(raw,sha256(raw).hexdigest()).tables['T1']
        return current_column(t,Grid(t),'R3C2',make(2026,period),whole=whole)

    def test_periods(self):
        for period,header in [('FY','2026년'),('H1','당반기'),('Q1','제7기 1분기'),
                              ('Q3','2026연도 (제7기 3분기)'),('Q3','당분기')]:
            self.assertTrue(self.valid(header,period))
        for header in ['2025년 제6기 3분기','당반기','전분기','제7기 1분기','매출액']:
            self.assertFalse(self.valid(header))
        self.assertFalse(self.valid('당분기',sub='3개월'))
        self.assertTrue(self.valid('당분기',sub='누적'))
        self.assertFalse(self.valid('매출액',caption='2026.07.01~2026.09.30'))
        self.assertTrue(self.valid('매출액',caption='2026.01.01~2026.09.30'))
        self.assertTrue(self.valid('매출액',caption='당분기와 전분기',whole=True))
        self.assertFalse(self.valid('매출액',caption='당분기와 전분기'))

    def test_group_boundaries(self):
        a=dict(parent='ALL',level='PRODUCT',table='T1',items=[dict(value='R2C2')])
        b=dict(a,items=[dict(value='R3C2')])
        merged,=combined_groups([a,b])
        self.assertEqual(len(merged['items']),2)
        for other in [a,dict(b,table='T2'),dict(b,level='SEGMENT'),dict(b,parent='S1')]:
            self.assertFalse(list(combined_groups([a,other])))


class SupervisorTests(TestCase):
    def setUp(self):
        self.data=('<P>(단위: 천원)</P><TABLE><TR><TH>품목</TH><TH>당기 누적 매출액</TH></TR>'
                   '<TR><TD>센서</TD><TD>70</TD></TR><TR><TD>광학</TD><TD>30</TD></TR></TABLE>').encode()
        self.row=dict(company='테스트',code='000001',scope='연결',currency='KRW',total=100000,
                      precision=1,parents=[],filing_sha=sha256(self.data).hexdigest())
        self.group=dict(parent='ALL',level='PRODUCT',table='T1',reason='반기 매출',items=[
            dict(label=f'R{i}C1',value=f'R{i}C2',adjustment=False) for i in (2,3)])

    def test_graph_decision_after_validation(self):
        with patch(__package__+'.revenue_supervisor.original_bytes',return_value=self.data):
            s=Session(self.row,None,dict(rounds=1,token_budget=50000),None)
        roles=[]
        def ask(role,prompt,payload,schema,limit):
            roles.append(role)
            if len(roles)==1:
                return dict(action='select',instruction='제품',keywords=['품목'],accepted=[])
            if role=='search':
                return dict(tables=['T1'],reason='매출')
            if role=='select':
                return dict(groups=[self.group],reason='품목')
            self.assertTrue(payload['must_finish'])
            self.assertEqual(payload['rounds'][0]['checks'][0][1],'pass')
            return dict(action='finish',accepted=[payload['candidates'][0]['id']])
        s.ask=ask
        result=s.execute()['result']
        self.assertEqual(roles,['supervisor','search','select','supervisor'])
        self.assertEqual(result['gap'],0)
        self.assertEqual(len(result['parents']),2)

    def test_search_constrains_table_ids(self):
        with patch(__package__+'.revenue_supervisor.original_bytes',return_value=self.data):
            session=Session(self.row,None,{},None)
        def ask(role,prompt,payload,schema,limit):
            self.assertEqual(schema['properties']['tables']['items']['enum'],['T1'])
            return dict(tables=['T1','T1','T2'],reason='test')
        session.ask=ask
        self.assertEqual(session.search(dict(plan=dict(keywords=[],instruction=''),root=[]))[0],['T1'])

    def test_joint_candidate_is_rechecked_at_finish(self):
        with patch(__package__+'.revenue_supervisor.original_bytes',return_value=self.data):
            session=Session(self.row,None,{},None)
        session.search=lambda s: (['T1'],'test')
        split=[dict(self.group,items=[item]) for item in self.group['items']]
        session.ask=lambda *args: dict(groups=split,reason='test')
        state=dict(session.initial_state(),plan=dict(action='select',instruction='test'))
        state.update(session.delegate(state))
        candidate,=state['candidates']
        self.assertEqual(candidate['gap'],0)
        self.assertEqual(len(candidate['parts']),2)
        state['plan']=dict(accepted=[candidate['id']])
        self.assertEqual(session.finish(state)['result']['gap'],0)
        session.r=dict(self.row,total=125000)
        state=dict(session.initial_state(),plan=dict(action='select',instruction='test'))
        self.assertEqual(session.delegate(state)['candidates'],[])

    def test_unseen_and_duplicate_rejected(self):
        cat=TableCatalog(self.data,self.row['filing_sha'])
        t=cat.tables['T1']
        with self.assertRaises(ValueError):
            check_group(self.row,[],cat,{},self.group)
        with self.assertRaises(ValueError):
            check_group(self.row,[],cat,{'T1':set(t.cells)},dict(self.group,items=self.group['items'][:1]*2))
        with self.assertRaises(ValueError):
            check_group(dict(self.row,total=200000),[],cat,{'T1':set(t.cells)},self.group)

    def test_affiliation_is_decided_by_supervisor(self):
        data=self.data+'<TABLE><TR><TD>전자 사업</TD><TD>감지기와 렌즈</TD></TR></TABLE>'.encode()
        cat=TableCatalog(data,sha256(data).hexdigest())
        root=[dict(name='부품부문',krw=100000,unit='원',table='T3',value='R2C4',adjustment=False)]
        seen={tid:set(t.cells) for tid,t in cat.tables.items()}
        group=dict(self.group,parent='S1',link_table='T2',link='R1C1')
        c=check_group(self.row,root,cat,seen,group)
        from .revenue_supervisor import compact
        partial=check_group(self.row,[dict(root[0],krw=120000)],cat,seen,group)
        self.assertEqual(compact(dict(partial,id='P'))['residual'],20000)
        with self.assertRaisesRegex(ValueError,'missing >= 30%'):
            check_group(self.row,[dict(root[0],krw=150000)],cat,seen,group)
        self.assertEqual(c['link_evidence']['cells']['R1C2'],'감지기와 렌즈')
        c['id']='C1'
        self.assertEqual(finalize(root,[c],[])['details'],[])
        self.assertEqual(finalize(root,[c],['C1'])['details'],[c])
        with self.assertRaisesRegex(ValueError,'unseen evidence'):
            check_group(self.row,root,cat,seen,dict(group,link='R9C9'))

    def test_conflicting_or_unknown_choice(self):
        root=[dict(table='T1',value='R3C4')]
        parts=[dict(table='T2',value='R2C3')]
        candidates=[dict(parent=p,id=p,parts=parts) for p in ('S1','S2')]
        out=finalize(root,candidates,['S1','S2','T4'])
        self.assertEqual(out['accepted'],['S1'])
        self.assertEqual(len(out['errors']),2)
        self.assertEqual(out['parents'],root)
