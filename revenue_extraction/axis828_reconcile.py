"""Revenue reconciliation from a single disclosure's typed facts. Never use benchmark values."""
from collections import defaultdict
from pathlib import Path
import csv
import hashlib
import json
import re

from axis828_report import SEG, PROD, SC, ADJ, audit, tags, digest
from detail_limits import rounding_limit

OP = 'OperatingSegmentsMember'
TOTAL = re.compile(r'^(?:Sub[Tt]otalOfSegments|TotalOfSegments|SegmentsTotal|TotalReportableSegments|TotalSegments|AllContinuingOperations)Member')
EXT_ADJ = re.compile(r'^(?:ConsolidationAdjustments?|IntersegmentTransactions?|EliminationOfIntersegmentAmounts)MemberOf(?:MaterialReconcilingItems|EliminationOfIntersegmentAmounts)Member')


def adjustment(member):
    return member in ADJ or bool(EXT_ADJ.match(member))


def address(f):
    return f['table'] + ':' + f['cell']


def value(rows):
    return sum(f['won'] for f in rows)


def near(rows, ref):
    # Use only presentation rounding to establish relationships, never the 1% pass threshold.
    return abs(value(rows) - ref['won']) <= rounding_limit(ref['scale'], (f['scale'] for f in rows))


def source_rows(d):
    # tags() already enforces the filing's statement scope, CFY2026dTQA and exact concept.
    out = []
    for f in tags(d):
        if not set(f['dims']) <= {SEG, SC}:
            continue
        if len(re.findall(r'Axis_', f['ctx'])) != 1 + len(f['dims']):
            continue
        meta = d['headings'][address(f)]
        out.append(dict(f, **meta))
    return out


def label(f):
    member = f['dims'].get(SEG, '')
    if not member:
        return '', ''
    paths = f['paths']
    for path in paths:
        for i, (_, text) in enumerate(path):
            if re.sub(r'\s+', '', text) in ('부문','영업부문','보고부문','사업부문'):
                for k, v in path[i+1:]:
                    if not re.fullmatch(r'부문|주요부문|보고부문|영업부문|부문의합계|누적|3개월|당분기|계속영업\(.*\)',re.sub(r'\s+','',v)):
                        return k, v
    for path in paths:
        for k, v in path:
            if len(v)<60 and not re.search(r'수익|매출|누적|3개월|부문합계|합계|공시금액|^부문$|^영업부문$|^보고부문$|^당분기|^계속영업',re.sub(r'\s+','',v)):
                return k,v
    return '', ''


def checked_bridge(parts, facts, concept, scale):
    """Require a unique adjustment signature with a disclosed gross anchor in the same table."""
    by_table = defaultdict(list)
    for f in facts:
        if set(f['dims']) == {SC} and f['code']==concept and f['scale']==scale:
            by_table[f['table']].append(f)
    signatures = {}
    for rows in by_table.values():
        anchors = [f for f in rows if f['dims'][SC]==OP]
        if len(anchors)!=1 or not near(parts, anchors[0]):
            continue
        adjs = [f for f in rows if f['dims'][SC] in ADJ]
        if not adjs:
            continue
        if len(rows)!=len(adjs)+1 or len({f['ctx'] for f in adjs})!=len(adjs):
            raise ValueError('조정표의 범위 또는 멤버 중복 확인')
        if any(f['neg']=='Y' for f in rows):
            raise ValueError('조정표 부호 확인')
        signature=tuple(sorted((f['dims'][SC],f['won']) for f in adjs))
        signatures.setdefault(signature,(adjs,anchors[0]))
    if len(signatures)>1:
        raise ValueError('같은 조정 전 금액에 상충하는 조정표')
    return next(iter(signatures.values()),([],None))


def build_group(key, rows, facts):
    table, concept, gross = key
    parts, totals, direct = [], [], []
    for f in rows:
        m = f['dims'][SEG]
        if TOTAL.match(m):
            totals.append(f)
        elif adjustment(m):
            direct.append(f)
        else:
            parts.append(f)
    if sum(f['won']>0 for f in parts)<2:
        raise ValueError('독립 양수 부문 2개 미만')
    members={f['dims'][SEG] for f in parts}
    if len(members)!=len(parts) or len(totals)>1:
        raise ValueError('부문 중복 또는 중첩 합계')
    scale=parts[0]['scale']
    if any(f['scale']!=scale for f in rows):
        raise ValueError('표시 단위 혼재')
    if totals:
        children=parts
        if totals[0]['dims'][SEG].startswith('AllContinuingOperationsMember'):
            children=[f for f in parts if not f['dims'][SEG].startswith('DiscontinuedOperationsMember')]
        if not near(children,totals[0]):
            raise ValueError('소계와 구성 행 불일치')
    notes=['소계 제외'] if totals else []
    anchors=[]
    local=[f for f in facts if f['table']==table and f['code']==concept]
    adjs=list(direct)
    if gross:
        if any(f['dims'].get(SC)!=OP for f in rows):
            raise ValueError('조정 전 기준 혼재')
        by_kind=defaultdict(list)
        for f in local:
            kind=f['dims'].get(SC,'')
            if adjustment(kind):
                by_kind[kind].append(f)
        for kind, candidates in by_kind.items():
            aggregate=[f for f in candidates if SEG not in f['dims'] or TOTAL.match(f['dims'][SEG])]
            detail=[f for f in candidates if f not in aggregate]
            if any(f['dims'][SEG] not in members for f in detail):
                raise ValueError('조정의 부문 귀속 불명')
            if len(aggregate)>1 or len({f['ctx'] for f in detail})!=len(detail):
                raise ValueError('조정 중복')
            if aggregate and detail and not near(detail,aggregate[0]):
                # Some filings populate unused per-segment cells with zero.
                if (kind=='EliminationOfIntersegmentAmountsMember'
                        and aggregate[0]['won']<0 and all(f['won']>=0 for f in detail)
                        and {f['dims'][SEG] for f in detail}==members
                        and value(detail)==-aggregate[0]['won']):
                    notes.append('양수 제거 내역과 음수 합계 절댓값 일치')
                elif any(f['won'] for f in detail):
                    raise ValueError('조정 세부와 소계 충돌')
            adjs.extend(aggregate or detail)
            if aggregate and detail:
                notes.append('조정 소계 1회')
            if not aggregate:
                notes.append('부문별 조정')
            if EXT_ADJ.match(kind):
                notes.append('확장 조정 멤버')
        if not adjs:
            adjs,anchor=checked_bridge(parts,facts,concept,scale)
            if anchor:
                notes.append('다른 표 조정')
                anchors.append(anchor)
    if adjs and not notes:
        notes.append('표내 조정')
    used=parts+adjs
    if any(f['neg']=='Y' or f['scale']!=scale for f in used):
        raise ValueError('부호 반전 또는 단위 확인')
    if len({address(f) for f in used})!=len(used) or len({f['ctx'] for f in used})!=len(used):
        raise ValueError('셀 또는 문맥 중복')
    return dict(table=table,code=concept,basis='조정 전 부문' if gross else '부문',parts=parts,
                adjustments=adjs,excluded=totals,anchors=anchors,notes=notes,total=value(used))


def reconcile(d):
    fs=source_rows(d)
    groups=defaultdict(list)
    for f in fs:
        dims=f['dims']
        if SEG in dims and not adjustment(dims.get(SC,'')):
            groups[f['table'],f['code'],SC in dims].append(f)
    checks=[]
    withheld=[]
    target=d.get('st',{}).get('TQA')
    for key,rows in groups.items():
        try:
            g=build_group(key,rows,fs)
        except ValueError as e:
            withheld.append([*key,str(e)])
            continue
        if target and target>0:
            g['diff']=g['total']-target
            g['exact']=abs(g['diff'])*2<=sum(f['scale'] for f in g['parts']+g['adjustments'])
            g['ok']=abs(g['diff'])*100<target
        else:
            g.update(diff=None,exact=False,ok=False)
        checks.append(g)
    return checks,withheld


def publish(folder):
    evidence = folder/'evidence.jsonl'
    if digest(evidence) != folder.name:
        raise ValueError('Evidence hash mismatch')
    inputs = json.loads((folder/'inputs.json').read_text(encoding='utf8'))
    inputs['evidence.jsonl'] = folder.name
    inputs['axis828_reconcile.py'] = digest(Path(__file__))
    version = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    out = folder/version
    out.mkdir(exist_ok=True)
    reports = []
    companies = [['code','name','receipt','scope','TQA','segment_before','segment_after',
                  'product','passing_groups','mixed','blocked','xml_sha256']]
    cells = [['code','name','receipt','group','concept','basis','role','table','cell','label_cell',
              'label_hint','raw','scale','won','ctx','group_total','diff','rounding','notes']]
    for line in evidence.read_text(encoding='utf8').splitlines():
        d = json.loads(line)
        fs = tags(d)
        old = audit(d, SEG, fs)
        prod = audit(d, PROD, fs)
        groups, blocked = reconcile(d)
        passed = [g for g in groups if g['ok']]
        status = old['status']
        if old['hits'] and (d.get('st',{}).get('TQA') or 0)>0:
            status = '통과' if passed else '검토' if groups else '검산 묶음 없음'
        mixed = bool(passed and len(groups)>len(passed))
        st = d.get('st',{})
        ident = [d['code'],d['name'],d['receipt']]
        companies.append(ident+[st.get('scope'),st.get('TQA'),old['status'],status,prod['status'],
                                len(passed),mixed,len(blocked),d.get('sha')])
        reports.append(dict(code=d['code'],name=d['name'],receipt=d['receipt'],st=st,
                            sha=d.get('sha'),before=old,product=prod,status=status,
                            mixed=mixed,checks=groups,blocked=blocked))
        for i,g in enumerate(groups,1):
            g['id'] = f"{d['code']}-{i}"
            if not g['ok']:
                continue
            for role in ('parts','adjustments','excluded','anchors'):
                for f in g[role]:
                    cells.append(ident+[g['id'],g['code'],g['basis'],role,f['table'],f['cell'],
                        *label(f),f['raw'],f['scale'],f['won'],f['ctx'],g['total'],g['diff'],
                        g['exact'],' / '.join(g['notes'])])
    if len(reports)!=828:
        raise ValueError('Incomplete cohort')
    for name, rows in [('companies.csv',companies),('segments.csv',cells)]:
        with (out/name).open('w',encoding='utf-8-sig',newline='') as stream:
            csv.writer(stream).writerows(rows)
    (out/'checks.json').write_text(json.dumps(reports,ensure_ascii=False),encoding='utf8')
    hashes = {name:digest(out/name) for name in ('companies.csv','segments.csv','checks.json')}
    manifest = dict(inputs=inputs,outputs=hashes,period='CFY2026dTQA',max_attempts=1,
                    check='abs(diff)*100 < TQA',source='DART main XML',llm=False)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    print(out, hashes, flush=True)
