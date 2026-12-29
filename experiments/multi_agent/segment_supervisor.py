"""Segment-first experiment with bounded delegation and retained product evidence."""
from copy import deepcopy
from . import revenue_supervisor as rs
from .batch_search_supervisor import BatchSearchSession


class SegmentSession(BatchSearchSession):
    def initial_state(self):
        return dict(super().initial_state(), product_tables=[], segment_attempts=0,
                    segment_evidence=[])

    def supervisor(self, s):
        self.goal={k:s[k] for k in ('segment_attempts','segment_evidence','product_tables')}
        update=super().supervisor(s)
        plan=update['plan']
        if plan['action']=='detail' and not self.retry:
            plan['reuse']=list(dict.fromkeys(s['product_tables']+plan.get('reuse',[])))[:4]
        return update

    def ask(self,role,prompt,payload,schema,limit):
        if role=='supervisor':
            schema=deepcopy(schema)
            payload=dict(payload,**self.goal)
            segments=[c['id'] for c in payload['candidates'] if c['level']=='SEGMENT']
            if not payload['root'] and not payload['must_finish']:
                if segments:
                    schema['properties']['action']=rs.enum(['detail'])
                    schema['properties']['accepted']=dict(type='array',items=rs.enum(segments),minItems=1,maxItems=1)
                elif self.goal['segment_attempts']:
                    more=(self.goal['segment_attempts']<self.cfg['segment_attempt_limit']
                          and self.goal['segment_evidence'])
                    schema['properties']['action']=rs.enum(['select','finish'] if more else ['finish'])
            prompt=rs.RULE+"""
목표는 공시의 사업부 → 제품·서비스 매출 계층 보존이다. 최초 select로 영업부문 주석의
보고부문 수익 및 조정액 원표를 우선 찾고 전사 품목표도 따로 보관한다. 검산 통과한 SEGMENT가
있으면 가장 적합한 하나를 accepted에 넣고 detail을 위임한다. 이미 고정된 root가 있으면
사업부별 제품·서비스를 detail로 찾고, 승인할 세부 후보가 있으면 finish의 accepted에
사업부당 하나씩 넣는다. 중복, 단순 수익인식 방식이나 수행의무를 제품으로 채택하지 않는다.
사업부 후보가 실패하거나 복수 사업부 매출표 단서가 있으면 보관된 제품표가 있어도
다른 근거를 지정해 select를 한 번 더 요청한다. 근거 없는 사업부를 만들지 않는다.
사업부 원표를 끝내 확보하지 못하면 검산된 전사 품목 후보 하나를 accepted로 채택한다.
must_finish이면 종료한다. accepted에는 후보 ID만 사용한다. 근거가 없으면 빈 배열.
"""
        elif role=='search' and not payload['root']:
            prompt+=' 영업부문 주석의 보고부문별 매출액·수익표와 제품표를 함께 찾는다. 재탐색 시 미열람 사업부 원표를 우선한다.'
        elif role=='select':
            prompt+=' 보고부문별 수익과 연결조정은 SEGMENT로 반드시 별도 제안한다. 품목만 보고 사업부를 추정하지 않는다.'
            schema=deepcopy(schema)
            schema['properties']['segment_clue']=rs.STR
            schema['required'].append('segment_clue')
            prompt+=' segment_clue에는 복수 사업부 또는 사업부 매출표의 구체적 단서를 쓴다. 품목만 있거나 근거가 없으면 빈 문자열.'
        answer=super().ask(role,prompt,payload,schema,limit)
        if role=='select':
            self.clue=answer.get('segment_clue','').strip()[:240]
            self.segment_tables=[g['table'] for g in answer['groups'] if g['level']=='SEGMENT']
        return answer

    def delegate(self,s):
        self.clue=''
        self.segment_tables=[]
        update=super().delegate(s)
        if s['plan']['action']=='select':
            entry=update['history'][-1]
            evidence=[k for k in self.segment_tables if k in entry['tables']]
            if self.clue:
                evidence.append(self.clue)
            # Preserve a search lead even if the first selection returned no cells.
            for tid in self.trace['initial']+self.trace['extra']:
                t=self.catalog.tables[tid]
                if ('영업부문' in t.section or '보고부문' in t.text[:200]) and any(
                        w in t.text[:400] for w in ('매출','수익')):
                    evidence.append(tid)
            update.update(segment_attempts=s['segment_attempts']+1,
                          segment_evidence=list(dict.fromkeys(evidence))[:8],
                          product_tables=list(dict.fromkeys(c['table'] for c in update['candidates']
                                                          if c['level']!='SEGMENT')))
        return update
