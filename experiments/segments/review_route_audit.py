"""Read-only routing study for the pinned 2026-Q3 results. No model or legacy imports."""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import json

HERE = Path(__file__).resolve().parent
BASE = HERE/'results/q3_828_axis_audit/v2'
EVIDENCE = '5bc83290c4e633eac67e2b8100df2d5e765e60e8bd46e81452259bc5218ebad3'
SEG = 'SegmentsAxis'
PROD = 'ProductsAndServicesAxis'


def load_run(folder, expected):
    manifest = (folder/'manifest.json').read_bytes()
    if hashlib.sha256(manifest).hexdigest() != expected:
        raise ValueError('manifest changed')
    spec = json.loads(manifest)
    data = (folder/'checks.json').read_bytes()
    if (spec['period']!='CFY2026dTQA' or spec['inputs']['evidence.jsonl']!=EVIDENCE or
            hashlib.sha256(data).hexdigest()!=spec['outputs']['checks.json']):
        raise ValueError('incompatible filing run')
    rows = json.loads(data)
    result = {r['code']:r for r in rows}
    if len(rows)!=828 or len(result)!=828:
        raise ValueError('unexpected cohort or duplicate')
    return result


def axis_info(groups, xml, axis):
    good = [g for g in groups if g['ok']]
    xml_groups = [x for x in xml if x['axis']==axis and x['ok']]
    signatures = {tuple(sorted((e['name'],e['won']) for e in x['entries'])) for x in xml_groups}
    refs = {(e['table'],e['cell']) for x in xml_groups for e in x['entries']}
    if good:
        source = 'XBRL'
    elif signatures:
        source = 'XML'
    else:
        source = '없음'
    flags = []
    if len(good)>1:
        flags.append('복수 묶음')
    if good and len(good)<len(groups):
        flags.append('판정 혼재')
    if good and not any(g['exact'] for g in good):
        flags.append('1% 기준만 충족')
    if source=='XML' and len(signatures)>1:
        flags.append('복수 구성')
    return [source,len(good),len(signatures),' / '.join(flags)],refs


def paired_inputs():
    seg = load_run(BASE/EVIDENCE/'2052129d1bc70f85dbc73e7f665c4c0c6d3f79eb242cf7c7da6a765425f36a15',
                   'bac553d9c7e523d63ddb99067d475dff7cd0ba6b392270b2536bd3711c5c98fc')
    prod = load_run(BASE/'product_xml/097a471c8e4acc5feaee',
                    'c2af004c0023235283e8308161d20138416102cc313dc19c4060c2883eff7d5d')
    for code,s in sorted(seg.items()):
        p = prod[code]
        if any(s[k]!=p[k] for k in ('receipt','sha','st')) or s['status']!=p['segment']:
            raise ValueError('inconsistent inputs '+code)
        yield s,p


def build():
    for s,p in paired_inputs():
        code=s['code']
        a,sa = axis_info(s['checks'],p['xml'],SEG)
        b,sb = axis_info(p['groups'],p['xml'],PROD)
        shared = sorted(f'{t}:{c}' for t,c in sa & sb) if a[0]==b[0]=='XML' else []
        if not p['receipt']:
            route = '본문 없음'
        elif not p['st']:
            route = '해시 불일치'
        elif (p['st'].get('TQA') or 0)<=0:
            route = '전사액 확인'
        elif a[0]!='없음':
            route = '양축 귀속 검토' if b[0]!='없음' else '사업부 기반 탐색'
        else:
            route = '제품 단독 검토' if b[0]!='없음' else '원문 재탐색'
        yield [code,p['name'],p['receipt'],route,*a,*b,' '.join(shared),p['sha']]


if __name__=='__main__':
    rows = list(build())
    dest = HERE/'results/review_route_audit_2026Q3.csv'
    with dest.open('w',encoding='utf-8-sig',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow('종목코드 회사 접수번호 제안경로 사업부출처 사업부XBRL통과수 사업부XML구성수 사업부검토 제품출처 제품XBRL통과수 제품XML구성수 제품검토 양축XML공유셀 원문SHA256'.split())
        writer.writerows(rows)
    print(Counter(r[3] for r in rows))
    print(Counter((r[4],r[8]) for r in rows))
    print('shared',sum(bool(r[-2]) for r in rows))
    print(hashlib.sha256(dest.read_bytes()).hexdigest())
