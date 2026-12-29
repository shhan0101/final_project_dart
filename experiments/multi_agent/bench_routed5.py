"""Isolated route benchmark. Reuses the DART-only five-company H1 input."""
import re
import sys
from . import script_hashes
from hashlib import sha256
from pathlib import Path

import report_period
from pipeline_paths import PIPELINE33

CODES = ('001040', '005930', '000660', '112290', '298020')


def main():
    batch = '--batch-search' in sys.argv
    if batch:
        sys.argv.remove('--batch-search')
        if '--parallel' in sys.argv or '--hd-input' in sys.argv:
            raise SystemExit('--batch-search is a separate live arm')
    six = '--six' in sys.argv
    if six:
        sys.argv.remove('--six')
        if '--hd' in sys.argv or '--hd-input' in sys.argv:
            raise SystemExit('--six includes HD')
    parallel = '--parallel' in sys.argv
    if parallel:
        sys.argv.remove('--parallel')
    if sys.argv[2:] not in (['--live'], ['--live', '--hd'], ['--hd-input']) or not re.fullmatch(r'[a-zA-Z0-9_]+', sys.argv[1]):
        raise SystemExit('bench_routed5.py RUN_ID --live [--hd|--six] [--parallel|--batch-search] | RUN_ID --hd-input')
    hd = '--hd' in sys.argv or '--hd-input' in sys.argv
    codes = ('267250',) if hd else CODES
    report_period.ACTIVE = report_period.PERIODS['h1']
    import selection_trial50 as trial
    trial.LIVE = '--live' in sys.argv
    src = PIPELINE33 / ('h1_hd267250_inputs' if hd else 'h1_dual5_v1_inputs')
    dest = PIPELINE33 / (('h1_hd267250_' if hd else 'h1_routed5_') + sys.argv[1])
    extra = PIPELINE33 / 'h1_hd267250_inputs'
    if six:
        dest = PIPELINE33 / ('h1_six_' + sys.argv[1])
    if parallel:
        dest = dest.with_name(dest.name + '_parallel')
    if batch:
        dest = dest.with_name(dest.name + '_batch_search')

    def guard(event, args):
        if event == 'open' and isinstance(args[0], str):
            p = Path(args[0]).absolute()
            if p.is_relative_to(trial.BASE) and not (p.is_relative_to(src) or p.is_relative_to(dest)
                                                     or (six and p.is_relative_to(extra))):
                raise PermissionError(p)
        trial.guard(event, args)

    sys.addaudithook(guard)
    from batch33_start import one, MODEL
    from . import revenue_supervisor as rs

    if '--hd-input' in sys.argv:
        from batch33_start import fresh_packets, save
        j = dict(code='267250', name='HD현대', market='KOSPI',
                 **report_period.filings(report_period.ACTIVE, set(codes))['267250'])
        packets = fresh_packets([j])
        src.mkdir()
        save(src, 'cohort', dict(cohort=[j], source='DART XML', period=report_period.ACTIVE.context,
             model=MODEL, rounds=4, token_budget=110000, retries=0, check='half displayed unit per source cell'))
        save(src, 'packets', packets)
        r = packets[0]['revenue']
        print(r['company'], r['route'], r['total'], [(v['name'], v['krw']) for v in r['parents']])
        return
    cfg = one(src, 'cohort')
    rows = [p['revenue'] for p in one(src, 'packets')]
    if six:
        hc = one(extra, 'cohort')
        if any(hc[k]!=cfg[k] for k in ('model','period','rounds','token_budget','retries')):
            raise ValueError('HD settings mismatch')
        codes = codes + ('267250',)
        cfg['cohort'].extend(hc['cohort'])
        rows.extend(p['revenue'] for p in one(extra,'packets'))
        cfg.update(company_workers=3, hd_input_file=next(extra.glob('packets-*.json')).name)
    if (tuple(r['code'] for r in rows) != codes or cfg['model'] != MODEL
            or cfg['period'] != report_period.ACTIVE.context or cfg['rounds'] != 4
            or cfg['token_budget'] != 110000 or cfg['retries'] != 0):
        raise ValueError('unexpected benchmark settings')
    for r, j in zip(rows, cfg['cohort'], strict=True):
        if (r['code'], r['receipt']) != (j['code'], j['receipt']):
            raise ValueError('filing mismatch')
    cfg.update(input_file=next(src.glob('packets-*.json')).name, arm='routed5',
               prior_responses=False, scripts=script_hashes())

    if batch:
        from .batch_search_supervisor import BatchSearchSession
        cfg.update(arm='batch_search', initial_previews=32, extra_previews=16, max_tables=4)
        rs.run(dest, cfg, rows, session_type=BatchSearchSession)
        return
    if parallel:
        from .parallel_supervisor import ParallelSession
        cfg.update(arm='parallel', detail_workers=3, company_workers=3 if six else 1)
        rs.run(dest, cfg, rows, session_type=ParallelSession)
        return

    class RoutedSession(rs.Session):
        def ask(self, role, prompt, payload, schema, limit):
            if role == 'supervisor':
                schema = rs.obj(**schema['properties'])
                actions = schema['properties']['action']['enum']
                if not payload['must_finish']:
                    if not payload['rounds']:
                        actions = ['detail' if payload['root'] else 'select']
                    elif 'detail' in actions and not payload['root']:
                        actions = ['detail', 'select']
                        schema['properties']['accepted'] = dict(
                            type='array', minItems=1, maxItems=1,
                            items=rs.enum([c['id'] for c in payload['candidates'] if c['level']=='SEGMENT']))
                    elif payload['root'] and payload['rounds'][-1]['role'] != 'evidence':
                        actions = actions + ['evidence']
                schema['properties']['action'] = rs.enum(actions)
                prompt += """
입력에 검산된 사업부가 있으면 바로 detail. 전사 금액만 있으면 사업부 매출표를 먼저 확보한다.
검산된 사업부 후보가 있으면 accepted에 해당 ID를 넣고 detail로 진행한다.
사업부 구분이 공시되지 않으면 전사 기준 제품표를 채택할 수 있다.
evidence는 귀속이 모호할 때만 사업 내용이나 관계표를 추가 조회하는 행동이다.
계열사 자체 매출은 그룹 매출로 간주하지 않는다. 이전 실패 사유를 보고 재탐색 여부를 결정한다."""
            if role in ('search', 'select') and not payload['root']:
                prompt = prompt.replace('품목별 금액이 있으면 부문 합계보다 우선한다.', '')
                prompt += ' 사업부별 금액과 연결조정이 있는 표를 우선한다. 사업부가 없을 때 전사 제품표를 사용한다.'
            return super().ask(role, prompt, payload, schema, limit)

        def supervisor(self, s):
            update = super().supervisor(s)
            if update['plan']['action'] == 'evidence':
                # Reuse the detail node's return edge, but collect only non-monetary evidence.
                update['plan']['action'] = 'detail'
                update['plan']['evidence_only'] = True
            return update

        def delegate(self, s):
            plan = s['plan']
            if not plan.get('evidence_only'):
                return super().delegate(s)
            terms = [rs.flat(w) for w in plan['keywords'] if w]
            candidates = []
            for k, t in self.catalog.tables.items():
                text = rs.flat(t.text)
                if k in self.seen or len(t.grid)<2 or not re.search('사업군|주요제품|주요사업|사업부문|보고부문', text[:300]):
                    continue
                candidates.append((sum(w in text for w in terms), k))
            ids = [k for _, k in sorted(candidates, key=lambda v:-v[0])[:3]]
            evidence = {k: self.view(k)['rows'][:8] for k in ids}
            self.context['business_evidence'] = evidence
            entry = dict(role='evidence', task=plan['instruction'], tables=ids, checks=[])
            return dict(history=s['history']+[entry], round=s['round']+1)

    rs.Session = RoutedSession
    rs.run(dest, cfg, rows)


if __name__ == '__main__':
    main()
