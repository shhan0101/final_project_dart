"""Extract and seal before evaluation. Run as a separate process from segments/."""
import sys
import re
from pathlib import Path


def restrict(event, args):
    if event=='socket.connect' and '--live' not in sys.argv:
        raise PermissionError('offline')
    if event != 'open':
        return
    path=str(args[0]).lower().replace(chr(92),'/')
    if 'results/' in path and not args[2] & 3:
        sub=path.split('results/',1)[1]
        allowed=('etf_q3_gate/kospi_q3_52s2igp9/output/', 'etf_q3_gate/kospi_q3_52s2igp9/universe.json',
                 'q3_sales_tables/basis_rows.csv','dependency_q3/edges.csv',
                 'theme_random20/sample.json','theme_random50/sample.json','theme_sealed/extract/api/')
        replay_only=('theme_pair_q3/', 'theme_random20/', 'theme_random50/')
        if not (sub.startswith(allowed) or '--replay' in sys.argv and sub.startswith(replay_only)
                or re.fullmatch('theme_sealed/[a-f0-9]{64}/frozen.json',sub)
                or '--sample' in sys.argv and Path(path)==Path(sys.argv[sys.argv.index('--sample')+1])):
            raise PermissionError('추출 입력 허용 목록 밖의 파일 '+path)
    if any(s in path for s in ('fsq.', 'fs-q', 'epic_excel', 'hankyung', '한경', '.xlsx',
                               'business_compare', 'theme_matches', '/evaluation/', 'report.html')):
        raise PermissionError('평가 자료 접근 금지')


if __name__=='__main__':
    sys.addaudithook(restrict)

import argparse
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import random20 as graph
from business20 import extract, geo, names, read, rows, U, W, flat, index, amount
from run_added30 import recover
from theme_ledger import freeze, ledger
from pair_tree import FinalRow

ROOT=Path('results/theme_sealed')
OLD=Path('results/theme_random20')
LAST=Path('results/theme_random50')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def legacy_pair(code):
    # Historical two-company branch only. No evaluation files or refined results.
    z=read(OLD/(code+'_final.json'))
    ctx=read(Path('results/theme_pair_q3/hierarchy')/(code+'_relations.json'))
    previous=read(Path('results/theme_pair_q3')/('result'+code+'.json'))
    for v in z['rows']:
        i=v['parent']
        if '#' in v['ref']:
            p=ctx['parents'][i]
            key=p['source'].split(':')[0]
            table=index(dict(code=code))['tables'][key]
            _=table.grid
            matches=[]
            for h in table.cells:
                try:
                    if amount(table,h)==p['won']:matches.append(h)
                except (ArithmeticError,TypeError,KeyError,ValueError):pass
            if len(matches)==1:v['ref']=key+':'+matches[0]
            z['reasons'][v['ref']]=previous['items'][i].get('why') or '공시 사업부 기준'
    z['reconciliation']=ledger(ctx['parents'],z['rows'],z['adjustments'],ctx['company_won'])
    return z


def alternative(code,kind,items,replay):
    # A geographic split cannot supply product-level labels. Do not carry it over.
    parents=[dict(id=i,name=n,won=v,refs=[ref],table=ref.split(':')[0],basis=kind,children=[])
             for i,(n,v,ref) in enumerate(items) if v>0]
    if not parents:return [],None
    for i,p in enumerate(parents):p['id']=i
    if not replay:
        tables=index(dict(code=code))['tables']
        ctx=dict(company=U[code]['name'],scope=kind,receipt=U[code]['q3'],parents=parents,
                 total=sum(p['won'] for p in parents),adjustments=[],relations={},
                 evidence={p['table']:tables[p['table']].grid for p in parents})
        z=graph.go(code,context=ctx)
        return z,z['reconciliation']
    # No independent model answer for these product rows in the old cache.
    rr=[dict(parent=p['id'],business=p['name'],label=p['name'],ref=p['refs'][0],won=p['won'],
             tag=30,theme=names[30],method='단일 태그' if '기타' in p['name'] else '혼합 매출 기타 배정') for p in parents]
    return dict(rows=rr,reasons={v['ref']:'공시 기타' if '기타' in v['label'] else '품목별 응답 캐시 없음. 신규 판정 필요' for v in rr}),ledger(parents,rr,[],None)


def process(code,replay):
    company=U[code]
    receipt=company.get('q3')
    url='https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+str(receipt or '')
    basis=[r for r in rows if r[0]==code]
    if not receipt:
        if not replay or not (LAST/(code+'_context.json')).exists():
            return dict(c=code,name=company['name'],url='',scope='없음',l=[],la=[],themes={},
                        note='공시 없음',audit=None,source='미확보')
        ctx=read(LAST/(code+'_context.json'))
        url=ctx['source']
        z=read(LAST/(code+'_final.json'))
        scope,l,la,note='펀드 IR',[],[],'공식 IR 참고용'
        audit=ledger([dict(id=0,name=company['name'],won=ctx['income'] and sum(ctx['income'].values())*10**6)],
                     z['rows'],[],None)
        source='기존 IR'
    else:
        scope,l,la,note=extract(code)
        if any(geo(r[6]) for r in basis):
            z,audit=alternative(code,scope,l,replay)
            source='지역 제외 후 품목'
            if not z:z=dict(rows=[],reasons={})
            if audit:
                # Never use a product sum as an independent company control.
                from theme_ledger import check
                target=read(W/'output'/(code+'.json'))['statement']
                audit['company']=check(audit['net'],target['TQA'] if scope!='별도' or target['scope']=='별도' else None,1)
        elif replay and (OLD/(code+'_final.json')).exists() and not (OLD/(code+'_tags.json')).exists():
            z=legacy_pair(code)
            audit=z['reconciliation']
            source='이전 별도 경로'
        elif not basis and not replay:
            z=dict(rows=[],reasons={});audit=None;source='사업부 없음'
        else:
            z=graph.go(code,replay=replay)
            audit=z['reconciliation']
            source='기존 응답 재검산' if replay else '공시 추출'
    groups={}
    labels={flat(n):n for n,_,_ in l}
    for raw in z['rows']:
        v=FinalRow.model_validate(raw)
        parent=labels.get(flat(v.business),v.business)
        why=z['reasons'].get(v.ref) or '근거 설명 미확보'
        method='강제 기타' if v.method=='혼합 매출 기타 배정' else v.method
        ref=v.ref
        for r in basis:
            if r[11]==ref and ref.startswith('R'):
                ref=' · '.join(r[4]+':'+h for h in ref.split(','))
                break
        groups.setdefault(parent,[]).append(dict(label=v.label,v=v.won,t=v.theme,tag=v.tag,
            sub=[names[t] for t in v.sub_tags],m=method,ref=ref,why=why,parent=v.parent))
    return dict(c=code,name=company['name'],url=url,scope=scope,l=l,la=la,themes=groups,
                note=note,audit=audit,source=source)


def collect(replay, sample):
    codes=read(sample)['codes']
    if not codes or len(codes)!=len(set(codes)) or not all(re.fullmatch('[0-9]{6}',c) and c in U for c in codes):
        raise ValueError('invalid sample')
    for c in codes:recover(c)
    run=ROOT/('regression' if replay else 'extract')
    run.mkdir(exist_ok=True,parents=True)
    graph.P=run
    inputs={str(p):digest(p) for p in [sample,Path('results/Q3_sales_tables/basis_rows.csv'),
        Path('results/dependency_q3/edges.csv'),W/'universe.json']}
    files=['collect50.py','theme_ledger.py','business20.py','random20.py','pair_tree.py',
           'tf50.py','tf50_split.py','ratio50.py','ratio50_v4.py','ratio50_verify.py','run_added30.py']
    config=dict(replay=replay,period='2026-Q3-YTD',max_search=2,detail_lt=5,company_lt=1,
                code={f:digest(Path(f)) for f in files},inputs=inputs)
    results=[]
    for folder in ([OLD,LAST] if replay else [run]):
        graph.cache20=folder/'api'
        graph.cache20.mkdir(exist_ok=True)
        subset=[c for c in codes if not replay or ((OLD/(c+'_final.json')).exists()==(folder==OLD))]
        with ThreadPoolExecutor(3) as pool:
            for record in pool.map(lambda c:process(c,replay),subset):
                c=record['c']
                record['cohort']=('기존' if folder==OLD else '신규') if replay else '신규'
                record['cache']={p.name:digest(p) for p in graph.cache20.glob(c+'_*.json') if p.stem.split('_')[-1] in ('1','2','3')}
                if U[c].get('q3'):record['filing_sha']=read(W/'output'/(c+'.json')).get('sha')
                results.append(record)
    results.sort(key=lambda d:codes.index(d['c']))
    if len(results)!=len(codes):raise ValueError('incomplete sample')
    return freeze(ROOT,dict(config=config,companies=results))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--replay',action='store_true')
    cli.add_argument('--sample',type=Path)
    cli.add_argument('--live',action='store_true')
    args=cli.parse_args()
    if args.replay and args.live:cli.error('replay is offline only')
    if not args.replay and not args.sample:cli.error('provide --sample with codes')
    print(collect(args.replay,args.sample or LAST/'sample.json'))
