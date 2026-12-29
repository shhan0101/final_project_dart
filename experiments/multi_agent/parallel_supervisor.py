"""Opt-in two-level revenue supervisor. No benchmark or evaluation inputs here."""
from concurrent.futures import ThreadPoolExecutor
from copy import copy, deepcopy
from threading import Lock

from . import revenue_supervisor as rs


class ParallelSession(rs.Session):
    """One planner per company. Each detail task owns its search and cell history."""

    def __init__(self, *args):
        super().__init__(*args)
        self.lock = Lock()
        self.owner = self
        self.target = None
        self.previous = {}
        self.incomplete = False

    def initial_state(self):
        return dict(super().initial_state(), total=self.r['total'], decisions=[],
                    origin='xbrl' if self.r['parents'] else 'pending')

    def record_response(self, role, prompt, payload, schema, response):
        # Only the call log is serialized. Model requests run concurrently.
        with self.lock:
            if response['status'] != 'completed':
                self.incomplete = True
            return rs.Session.record_response(self.owner, role, prompt, payload, schema, response)

    def ask(self, role, prompt, payload, schema, limit):
        if role in ('select', 'detail'):
            schema = deepcopy(schema)
            fields = schema['properties']['groups']['items']['properties']
            fields['parent'] = rs.enum([self.target or 'ALL'])
            fields['level'] = rs.enum(['PRODUCT' if self.target else 'SEGMENT'])
            if role == 'select':
                prompt = rs.RULE + """
공시의 사업부별 당기 매출과 부호 있는 연결조정 셀을 선택한다. parent는 ALL.
단순 품목·지역·고객 분류는 사업부가 아니다. 사업부 원표가 없으면 groups=[].
각 후보는 한 표만 사용한다.""" + rs.CELLS
        return super().ask(role, prompt, payload, schema, limit)

    def fallback(self):
        src = self.r['total_source']
        return [dict(name='전사(사업부 미확보)', krw=self.r['total'], adjustment=False,
                     table=src['table'], value=src['cell'], unit=src['unit'],
                     sources=[src], assumed_single=True)]

    def supervisor(self, s):
        # The model sees the same action schema regardless of the XBRL route.
        schema = rs.obj(**rs.PLAN['properties'], targets=rs.STRINGS,
                        assume_single=dict(type='boolean'))
        if s['root']:
            done = {c['parent'] for c in s['candidates']}
            targets = [p['id'] for p in rs.summary(s['root'])
                       if not p['adjustment'] and p['amount'] > 0 and p['id'] not in done
                       and sum(h.get('target') == p['id'] for h in s['history']) < 2]
            schema['properties']['targets'] = (dict(type='array', items=rs.enum(targets))
                                                if targets else dict(rs.STRINGS, maxItems=0))
        payload = dict(total=s['total'], root=rs.summary(s['root']), origin=s['origin'],
                       candidates=[rs.compact(c) for c in s['candidates']],
                       rounds=s['history'], round_limit=self.cfg['rounds'],
                       rounds_left=self.cfg['rounds']-s['round'],
                       tokens_left=self.cfg['token_budget']-self.used)
        if s['root']:
            payload['eligible_targets'] = targets
        prompt = rs.RULE + """
전사 매출 total, 검산된 사업부 root, 후보와 시도 이력을 보고 다음 작업을 직접 결정한다.
select: 전사만 있고 유효 사업부가 없으면 전사와 대조할 사업부 원표를 탐색한다. 최대 2회.
detail: root가 있으면 해당 사업부 금액을 기준으로 제품별 매출을 찾는다.
root가 아직 없으면 검산된 SEGMENT 후보 ID 하나를 accepted에 넣어 사업부를 확정한다.
2회 탐색 후에도 적합한 사업부가 없을 때만 assume_single=true로 전사를 임시 S1로 사용한다.
detail의 targets에는 탐색할 양수 사업부 ID(S1 등)를 지정한다. 후보 안의 사업부도 나열 순서대로
S1부터 번호를 붙인다. 조정행은 번호에는 포함하되 대상에서 제외한다. 가능한 한 병렬로 위임한다.
미확보 부문만 최대 한 번 더 탐색할 수 있다. 추가 근거가 없으면 상위를 유지하고 사유를 쓴다.
eligible_targets가 제공되면 그 안에서만 대상을 선택한다. 잔여가 있어도 검산 통과 후보가 있으면
해당 부문은 탐색 완료다. eligible_targets가 빈 배열이면 finish하고 최종 채택을 판단한다.
finish: 모든 대상에 한 번 이상 시도했거나 한도에 도달하면 최종 판단한다. 미확보 부문을 재탐색할
가치가 있으면 먼저 detail을 선택한다. 명확히 귀속되는 후보만 부문당 하나씩 accepted에 넣는다.
계열사 자체 금액과 중복 매출은 제외한다. 한도 소진 시 finish만 가능하다.
사용하지 않는 targets와 accepted는 [], assume_single은 false. instruction에 다음 검색 전략을 쓴다."""
        for _ in range(2):
            decision = self.ask('supervisor', prompt, payload, schema, 2400)
            try:
                update = self.validate_plan(s, decision)
            except ValueError as exc:
                payload.update(rejected=decision, error=str(exc))
                payload['tokens_left'] = self.cfg['token_budget']-self.used
                continue
            return dict(update, plan=decision, decisions=s['decisions']+[decision])
        # Do not invent an action or an assumed segment after invalid model output.
        raise ValueError('invalid supervisor plan: '+payload['error'])

    def validate_plan(self, s, plan):
        action, ids = plan['action'], plan['accepted']
        root, candidates = s['root'], s['candidates']
        targets = plan.get('targets', [])
        assume = plan.get('assume_single', False)
        limit = s['round'] >= self.cfg['rounds'] or self.used >= self.cfg['token_budget']
        if action != 'finish' and limit:
            raise ValueError('탐색 한도 소진. finish 필요')
        if action != 'detail' and (targets or assume):
            raise ValueError('targets와 assume_single은 detail 전용')
        choices = {c['id']: c for c in candidates}
        if any(k not in choices for k in ids) or len(ids) != len(set(ids)):
            raise ValueError('존재하는 후보 ID만 중복 없이 지정')
        attempts = [h for h in s['history'] if h['role'] == 'select']
        if action == 'select':
            if root or ids or len(attempts) >= 2:
                raise ValueError('확정 사업부가 없을 때만 최대 2회 select, accepted=[]')
            return {}
        update = {}
        if action == 'detail':
            if root:
                if ids or assume:
                    raise ValueError('확정된 root를 유지하고 accepted=[], assume_single=false')
            elif assume:
                if ids or len(attempts) < 2 or all(h.get('incomplete') for h in attempts):
                    raise ValueError('사업부 탐색 후 미확보인 경우에만 단일 가정 가능')
                root = self.fallback()
                update.update(root=root, candidates=[], origin='assumed_single')
            else:
                if len(ids) != 1 or choices[ids[0]]['level'] != 'SEGMENT':
                    raise ValueError('사업부가 없으면 select 또는 검산된 사업부 후보 1개 채택 필요')
                chosen = choices[ids[0]]
                root = rs.check_group(self.r, [], self.catalog, self.seen, chosen['proposal'])['parts']
                update.update(root=root, candidates=[], origin='disclosure')
        active = {f'S{i}' for i,p in enumerate(root, 1) if not p['adjustment'] and p['krw'] > 0}
        count = {k: sum(h.get('target') == k and not h.get('skipped') for h in s['history'])
                 for k in active}
        if action == 'finish':
            if 'targets' not in plan:
                raise ValueError('Orchestrator 응답 미완료')
            failed = len(attempts) == 2 and all(h.get('incomplete') for h in attempts)
            if not limit and not failed and (not root or 0 in count.values()):
                raise ValueError('미탐색 사업부가 남아 있음. 먼저 select 또는 detail 필요')
            if not root and len(ids) > 1:
                raise ValueError('전사 기준 사업부 후보는 1개만 선택')
            return update
        if action != 'detail' or not targets or len(set(targets)) != len(targets):
            raise ValueError('detail 대상 ID를 중복 없이 지정')
        done = {c['parent'] for c in candidates}
        if any(k not in active or k in done or count[k] >= 2 for k in targets):
            raise ValueError('양수 미확보 사업부만 최대 2회. 조정행 제외')
        return update

    def delegate(self, s):
        if s['plan']['action'] == 'select':
            self.incomplete = False
            plan = dict(s['plan'], instruction='사업부별 매출 및 연결조정 원표 탐색. ' + s['plan']['instruction'])
            result = super().delegate(dict(s, plan=plan))
            result['history'][-1]['incomplete'] = self.incomplete
            return result
        jobs = [(sid, s['root'][int(sid[1:])-1]) for sid in s['plan']['targets']]
        candidates = list(s['candidates'])
        history = list(s['history'])
        with ThreadPoolExecutor(max_workers=self.cfg.get('detail_workers', 3)) as pool:
            results = list(pool.map(lambda job: self.detail_job(s, *job), jobs))
        for sid, worker, result in results:
            if not worker:
                history.append(dict(target=sid, role='detail', tables=[], checks=[], skipped='budget'))
                continue
            entry = result['history'][-1]
            entry.update(target=sid, incomplete=worker.incomplete)
            history.append(entry)
            self.previous[sid] = worker.seen
            for tid in worker.seen:
                self.catalog.tables[tid] = worker.catalog.tables[tid]
                self.seen[tid] = worker.seen[tid]
            candidates.extend(result['candidates'])
        return dict(history=history, candidates=candidates, round=s['round']+1)

    def detail_job(self, s, sid, parent):
        if self.used >= self.cfg['token_budget']:
            return sid, None, None
        worker = copy(self)
        worker.target = sid
        worker.incomplete = False
        worker.seen = dict(self.previous.get(sid, {}))
        worker.catalog = copy(self.catalog)
        worker.catalog.tables = self.catalog.tables.copy()
        worker.context = dict(self.context, target=sid, target_amount=parent['krw'], origin=s['origin'])
        plan = dict(s['plan'], keywords=[parent['name'], *s['plan']['keywords']],
                    instruction=f"{sid} {parent['name']}의 세부 제품·서비스만 탐색. " + s['plan']['instruction'])
        job = dict(s, plan=plan, candidates=[], history=[])
        with rs.tracing_context(enabled=False):
            result = rs.Session.delegate(worker, job)
        entry = result['history'][-1]
        for i, c in enumerate(result['candidates'], 1):
            new = f'{sid}_{s["round"]+1}_{i}'
            for check in entry['checks']:
                if check[0] == c['id']:
                    check[0] = new
            c['id'] = new
        return sid, worker, result

    def view(self, tid):
        # Session.view annotates the table in place. Isolate overlapping selections.
        if self.target:
            self.catalog.tables[tid] = copy(self.catalog.tables[tid])
        return super().view(tid)

    def finish(self, s):
        update = super().finish(s)
        update['result']['origin'] = s['origin']
        return update
