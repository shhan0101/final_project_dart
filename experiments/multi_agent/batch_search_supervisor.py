"""Joint detail search with one optional, Finder-directed catalog expansion."""
from copy import deepcopy

from . import revenue_supervisor as rs


def progress(root, candidates, history):
    covered = {c['parent'] for c in candidates}
    status = {}
    for p in rs.summary(root):
        sid = p['id']
        if p['adjustment'] or p['amount'] <= 0:
            continue
        n = sum(sid in entry.get('targets', []) for entry in history)
        status[sid] = ('VALIDATED' if sid in covered else 'PENDING' if not n
                       else 'FAILED' if n == 1 else 'EXHAUSTED')
    return status


class BatchSearchSession(rs.Session):
    def ask(self, role, prompt, payload, schema, limit):
        if role == 'supervisor':
            schema = deepcopy(schema)
            if not payload['must_finish']:
                if not payload['rounds']:
                    schema['properties']['action'] = rs.enum(['detail' if payload['root'] else 'select'])
                elif payload['root'] and not self.eligible:
                    schema['properties']['action'] = rs.enum(['finish'])
            # The first detail pass covers every eligible segment, even when
            # the supervisor locks a newly selected segment table in this turn.
            if self.retry and self.eligible:
                schema['properties']['targets'] = dict(type='array', items=rs.enum(self.eligible))
                schema['required'].append('targets')
            if self.seen and not payload['must_finish']:
                schema['properties']['reuse'] = dict(type='array', items=rs.enum(self.seen), maxItems=4)
                schema['required'].append('reuse')
            payload = dict(payload, segment_status=self.status)
            prompt += """
전사 매출만 있으면 사업부 원표를 우선 탐색하고, 구분이 없으면 전사 제품표를 직접 채택한다.
최초 detail은 전 부문 일괄 탐색이다. 이후에는 FAILED 중 추가 탐색 가치가 있는 ID만
targets에 지정한다. finish는 targets=[]. reuse는 기존 표에서 다른 셀이나 귀속 근거를
다시 확인할 때만 해당 표 ID를 넣고 일반적으로 비워 둔다."""
        elif role == 'detail':
            schema = deepcopy(schema)
            schema['properties']['groups']['items']['properties']['parent'] = rs.enum(self.targets)
            payload = dict(payload, targets=self.targets)
            prompt += ' targets에 지정된 사업부만 일괄 추출한다. 다른 사업부는 근거로만 참고한다.'
        elif role == 'select':
            prompt = prompt.replace('품목별 금액이 있으면 부문 합계보다 우선한다.', '')
            prompt += ' 사업부와 조정액 원표를 우선하고, 구분이 없으면 전사 제품표도 허용한다.'
        return super().ask(role, prompt, payload, schema, limit)

    def supervisor(self, s):
        self.status = progress(s['root'], s['candidates'], s['history'])
        self.retry = any(h['role'] == 'detail' for h in s['history'])
        self.eligible = [k for k,v in self.status.items() if v in ('PENDING','FAILED')]
        update = super().supervisor(s)
        plan = update['plan']
        if plan['action'] == 'detail':
            if self.retry:
                targets = [k for k in dict.fromkeys(plan.get('targets', [])) if k in self.eligible]
                if not targets:
                    targets = self.eligible
            else:
                root = update.get('root', s['root'])
                targets = list(progress(root, [], []))
            if not targets:
                raise ValueError('detail without eligible segments')
            plan['targets'] = targets
        return update

    def extra_tables(self, query, excluded):
        # Include textual business evidence, even when a table has no numbers.
        ids = []
        cursor = 0
        while cursor is not None and len(ids) < 16:
            page = self.catalog.search_tables(query=query, cursor=cursor, limit=20)
            for card in page['tables']:
                if (card['table'] not in excluded and not card['nested_in']
                        and not card['has_children'] and card['rows'] >= 2):
                    ids.append(card['table'])
                    if len(ids) == 16:
                        break
            cursor = page['next_cursor']
        return ids

    def search(self, s):
        plan = s['plan']
        reuse = [k for k in dict.fromkeys(plan.get('reuse', [])) if k in self.seen][:4]
        initial = (reuse + rs.shortlist(self.catalog, plan['keywords'], self.seen, exclude=self.seen))[:32]
        self.trace = dict(initial=initial, extra=[], query='', reuse=reuse)
        common = dict(objective=plan['instruction'], root=rs.summary(s['root']),
                      targets=plan.get('targets', []), already_seen=list(self.seen))

        def choose(ids, retained=None):
            more = retained is None
            options = (retained or []) + ids
            previews = []
            for tid in options:
                t = self.catalog.tables[tid]
                previews.append([tid, t.section[-70:], t.pre[-55:], t.text[:175], len(t.grid)])
            fields = dict(tables=dict(type='array', items=rs.enum(options), maxItems=4), reason=rs.STR)
            prompt = rs.FINDER + ' 한 표가 충분하면 그 하나만 선택한다. 적합한 표가 없으면 빈 배열.'
            if more:
                fields['query'] = rs.STR
                prompt += """
후보가 부족할 때만 query에 새 검색어를 공백으로 구분해 넣는다. 필요한 기존 후보는 tables에
남긴다. 추가 검색은 한 번만 가능하다. 충분하면 query는 빈 문자열이다."""
            else:
                prompt += ' 기존에 남긴 후보와 추가 후보를 합쳐 최종 0~4개만 선택한다.'
            found = self.ask('search', prompt, dict(common, catalog=previews,
                             retained=retained or []), rs.obj(**fields), 4000)
            selected = [k for k in dict.fromkeys(found['tables']) if k in options][:4]
            return selected, found['reason'], found.get('query', '').strip()[:160]

        if initial:
            selected, reason, query = choose(initial)
        else:
            selected, reason, query = [], '최초 후보 없음', ' '.join(plan['keywords'])[:160]
        if query and self.used < self.cfg['token_budget']:
            extra = self.extra_tables(query, set(initial) | set(self.seen))
            self.trace.update(query=query, extra=extra)
            if extra:
                final, why, _ = choose(extra, selected)
                if not why.endswith(' incomplete'):
                    return final, why
        return selected, reason

    def delegate(self, s):
        self.targets = s['plan'].get('targets', [])
        update = super().delegate(s)
        entry = update['history'][-1]
        entry.update(targets=self.targets, query=self.trace['query'],
                     extra_count=len(self.trace['extra']), reuse=self.trace['reuse'])
        return update

    def finish(self, s):
        update = super().finish(s)
        result = update['result']
        accepted = {c['parent'] for c in result['details']}
        result['segment_status'] = {
            sid: 'ACCEPTED' if sid in accepted else 'PARENT_ONLY'
            for sid in progress(s['root'], s['candidates'], s['history'])
        }
        return update
