"""Strict DART Q3 YTD route. Keep product and obligation evidence separate."""
from report_period import ACTIVE as PERIOD_SPEC
from collections import defaultdict
import re

from all_table_candidates import Grid, SCALES, TABLES, Table, clean, flat, label_for, label_span, pos, won
from stage1_axes import CODES, CON, PROD, SC, SEG, parse

PERIOD = PERIOD_SPEC.context
OBLIGATION = 'PerformanceObligationsAxis'
ADJUSTMENTS = {'MaterialReconcilingItemsMember', 'EliminationOfIntersegmentAmountsMember'}


def tagged_groups(t, scope):
    if t.unit not in SCALES or not t.grid:
        return
    target = {'연결': 'ConsolidatedMember', '별도': 'SeparateMember'}[scope]
    groups = defaultdict(list)
    invalid = set()
    for cell, meta in t.meta.items():
        code = meta.get('ACODE')
        ctx = meta.get('ACONTEXT', '')
        if code not in CODES or not ctx.startswith(PERIOD + '_'):
            continue
        try:
            _, pairs = parse(ctx)
        except ValueError:
            invalid.add(code)
            continue
        if [m for _, ax, _, m in pairs if ax == CON] != [target]:
            continue
        dims = {ax: m for _, ax, _, m in pairs if ax != CON}
        if not dims:
            continue
        if (len(dims) != len(pairs)-1 or meta.get('ANEGATED') == 'Y'
                or meta.get('ADECIMAL') != str(1-len(str(SCALES[t.unit])))):
            invalid.add(code)
            continue
        try:
            amount = won(t, cell, t.unit)
        except (ValueError, ArithmeticError):
            invalid.add(code)
            continue
        groups[code].append(dict(value=cell, krw=amount, dims=dims, context=ctx))
    for code, rows in groups.items():
        if code not in invalid:
            yield code, rows


def segment_group(t, code, rows, total):
    context = flat(t.pre[-100:] + t.text[:130])
    if (not re.search('영업부문|보고부문|사업부문', context)
            or re.search('품목별|제품별|지역별|국가별|고객별|법인별', context)):
        return
    members = set()
    adjustments = set()
    for row in rows:
        dims = row['dims']
        if set(dims) == {SC} and dims[SC] in ADJUSTMENTS:
            adjustments.add(row['value'])
        elif (set(dims) in ({SEG}, {SEG, SC})
              and dims.get(SC, 'OperatingSegmentsMember') == 'OperatingSegmentsMember'
              and dims[SEG] not in members and row['krw'] >= 0
              and not re.search('Total|Subtotal|Reconciling|Elimination|ByItem|Geographic', dims[SEG])):
            members.add(dims[SEG])
        else:
            return
    if len(members) < 2 or len(adjustments) > 1:
        return
    gap = sum(r['krw'] for r in rows) - total
    if 2*abs(gap) > len(rows)*SCALES[t.unit] + 1:
        return
    coords = [pos(r['value']) for r in rows]
    vertical = len({x for y,x in coords}) == 1
    if not vertical and len({y for y,x in coords}) != 1:
        return
    grid = Grid(t)
    span = label_span(coords, vertical)
    items = []
    names = set()
    for row, (y,x) in zip(rows, coords):
        label, name = label_for(grid, y, x, vertical, span)
        adj = row['value'] in adjustments
        if (not label or name in names or not re.search('[가-힣A-Za-z]', name)
                or adj != bool(re.search('조정|제거|상계|내부거래', name))
                or re.search('합계|소계|총계|지역|국내|해외|주식회사', name)):
            return
        names.add(name)
        items.append(dict(label=label, name=name, value=row['value'], adjustment=adj,
                          krw=row['krw'], context=row['context']))
    return dict(table=t.id, concept=code, unit=t.unit, items=items, gap=gap)


def inspect_tags(xml, scope, total):
    matches, detail = [], []
    for i, m in enumerate(TABLES.finditer(xml), 1):
        raw = m[0]
        if PERIOD not in raw or (SEG not in raw and PROD not in raw):
            continue
        t = Table(i, raw, '', clean(xml[max(0,m.start()-1400):m.start()])[-370:], '')
        for code, rows in tagged_groups(t, scope):
            grid = Grid(t)
            for r in rows:
                if {PROD, OBLIGATION}.intersection(r['dims']):
                    y, x = pos(r['value'])
                    labels = grid.head(y,x) + grid.left(y,x)
                    detail.append(dict(table=t.id, concept=code, unit=t.unit,
                                       labels={k:t.cells[k] for k in labels}, **r))
            match = segment_group(t, code, rows, total)
            if match:
                matches.append(match)
    return dict(candidates=matches, detail_facts=detail,
                detail_checks=detail_checks(matches, detail))


def detail_checks(matches, facts):
    """Check only explicit segment cross-tabs. Never allocate product-only amounts."""
    if len(matches) != 1:
        return []
    match, = matches
    groups = defaultdict(list)
    for fact in facts:
        dims = fact['dims']
        for axis in (PROD, OBLIGATION):
            if set(dims) == {SEG, axis}:
                groups[fact['table'], fact['concept'], axis, dims[SEG]].append(fact)
    checks = []
    for (table, concept, axis, member), rows in groups.items():
        if len(rows) < 2 or len({r['dims'][axis] for r in rows}) != len(rows):
            continue
        labels = set.intersection(*(set(map(flat, r['labels'].values())) for r in rows))
        parents = [p for p in match['items'] if not p['adjustment'] and p['name'] in labels]
        if len(parents) != 1:
            continue
        parent, = parents
        gap = sum(r['krw'] for r in rows) - parent['krw']
        tolerance = SCALES[match['unit']] + sum(SCALES[r['unit']] for r in rows)
        checks.append(dict(table=table, concept=concept, axis=axis, member=member,
                           parent=parent['value'], cells=[r['value'] for r in rows],
                           gap=gap, reconciled=2*abs(gap)<=tolerance))
    return checks


def choose_tagged(packet, private, row):
    matches = packet.get('tags', {}).get('candidates', [])
    if len(matches) != 1:
        return
    candidate, = matches
    for number, (tid, raw, _) in private.items():
        if tid == candidate['table']:
            return dict(**row, original_number=number, original_table=tid, original_forced=False,
                        status='xbrl', number=number, table=tid, raw=raw, checked=True,
                        state=dict(verified=True, method='xbrl'), next_step='detail',
                        tagged=candidate)


def tagged_parents(t, candidate, scope, total):
    from detail_pilot import restore
    if not any(segment_group(t, code, rows, total) == candidate
               for code, rows in tagged_groups(t, scope)):
        raise ValueError('DART segment evidence changed')
    items = [{k:r[k] for k in ('label','value','adjustment')} for r in candidate['items']]
    parts = restore(t, items)
    return parts, candidate['gap']
