"""Run from segments. This entrypoint only reads the disclosure side."""
from pipeline_paths import DART_XML
from pathlib import Path
import sys
import re
if __name__=='__main__' and '--select-table' in sys.argv:
    from choose_filing_table import main as select_table
    select_table()
    sys.exit(0)
if __name__=='__main__' and '--all-tables' in sys.argv:
    from all_table_candidates import main as scan_all
    scan_all()
    sys.exit(0)
if __name__=='__main__' and '--basis-only' in sys.argv:
    # Keep legacy samples, API caches and evaluation files out of this run.
    def basis_guard(event,args):
        if event in ('socket.connect','socket.getaddrinfo') and '--live' not in sys.argv:
            raise PermissionError('offline')
        if event!='open' or not isinstance(args[0],str):
            return
        path=Path(args[0]).resolve()
        root=Path(__file__).resolve().parent
        if any(word in path.as_posix().lower() for word in ('한경','fs-q','fsq.','hankyung','epic_excel','/evaluation/')):
            raise PermissionError(path)
        if path.is_relative_to(root/'results/review_basis'):
            return
        if path.is_relative_to(root/'results/q3_828_axis_audit/v2') and path.name in ('manifest.json','checks.json','evidence.jsonl'):
            return
        if path.is_relative_to(DART_XML) and path.suffix=='.xml':
            return
        if path.is_relative_to(root/'results') or path.suffix.lower() in ('.xml','.csv','.xlsx','.xls','.db','.jsonl','.tsv','.sqlite') or (path.suffix=='.json' and path.is_relative_to(root.parents[1]) and not path.is_relative_to(root/'.venv')):
            raise PermissionError(path)
    sys.addaudithook(basis_guard)
    from review_basis import main
    main()
    sys.exit(0)
# Windows spawn re-imports the entrypoint before loading the pool task.
if __name__=='__mp_main__' and '--all-tables' in sys.argv:
    import all_table_candidates  # installs the disclosure-only guard
else:
    import collect50 as pipeline
    basis_path=None
    if __name__=='__main__' and '--basis-run' in sys.argv:
        key=sys.argv[sys.argv.index('--basis-run')+1]
        if not re.fullmatch('[0-9a-f]{64}',key):
            raise ValueError('expected frozen basis SHA-256')
        basis_path=Path('results/review_basis')/key
    if __name__=='__main__':
        def guard(event,args):
            if event=='open' and basis_path and Path(str(args[0]))==basis_path/'frozen.json':
                return
            if event=='open' and Path(str(args[0]))==pipeline.LAST/'088980_context.json':
                return  # official IR input only
            pipeline.restrict(event,args)
        sys.addaudithook(guard)
    import random20 as g
    import revenue_checks as checks
    from hashlib import sha256
    from theme_ledger import freeze
    import json
    from business20 import geo,extract
    from concurrent.futures import ThreadPoolExecutor
    import threading

    ROOT=Path('results/theme_sealed/extract/review')
    ROOT.mkdir(exist_ok=True,parents=True)
    g.P=ROOT
    g.cache20=ROOT.parent/'api'/'roles'
    g.cache20.mkdir(exist_ok=True,parents=True)
    sample=pipeline.LAST/'sample.json'
    codes=g.read(sample)['codes']
    assert len(codes)==len(set(codes))==50

    def prepare_selected(row):
        from review_basis import restore
        return restore(row)

    def step_one(code,ctx):
        prompt=g.prompt1.split('별도 매출로')[0]+"""
금액 분리가 안 돼도 서로 다른 현재 사업을 모두 탐지. 기업명으로 일괄 판정 금지. 고객 산업, 도입 기술, 투자 계획 제외. 공시 기타는 30.
모든 parents id당 하나. primary는 주된 매출 테마 번호 1~30 하나. candidates는 실제 병행 사업 후보 번호 배열. 혼합이거나 불확실하면 ambiguous=true와 이유. 증거 부족시 30과 ambiguous=true.
{"items":[{"id":0,"primary":1,"candidates":[],"ambiguous":false,"reason":"애매한 이유 또는 빈 문자열","source":"T번호 또는 II번호","quote":"연속 원문 40자 이내","why":"실제 품목과 대표 후보 근거"}]}"""
        return g.luna(code,1,prompt,ctx)


    def prepare(c):
        if not g.U[c].get('q3'):
            ir=g.read(pipeline.LAST/(c+'_context.json'))
            total=sum(ir['income'].values())*10**6
            parent=dict(id=0,won=total,name='펀드 운용수익',table='IR',refs=['IR'],children=[],basis='공식 IR')
            return dict(ts={},ctx=dict(company=ir['company'],url=ir['source'],scope=ir['scope'],total=total,
                     parents=[parent],adjustments=[],relations={},evidence={'IR':ir['income']}))
        raw=g.initial(dict(c=c))
        x=raw['ctx']
        if any(geo(n['name']) for n in x['parents']):
            scope,items,_,_=extract(c)
            if not items:raise ValueError('no alternative for region')
            ns=[]
            for name,v,ref in items:
                if v<=0:continue
                key=ref.split(':')[0]
                ns.append(dict(id=len(ns),name=name,won=v,table=key,refs=[ref],basis=scope,children=[]))
                x['evidence'][key]=raw['ts'][key].grid[:25]
            x.update(parents=ns,adjustments=[],scope=scope)
        return raw

    def classify(state):
        ctx=state['ctx']
        answer=step_one(state['c'],ctx)
        items=[];ranked={};todo=[]
        for n in ctx['parents']:
            i=n['id']
            a=next((v for v in answer['items'] if v.get('id')==i),{})
            other='기타' in g.flat(n['name'])
            tags=[30] if other else list(dict.fromkeys(t for t in [a.get('primary')]+(a.get('candidates') or []) if g.valid_tag(t))) or [0]
            ranked[i]=tags
            ambiguous=not other and (len(tags)>1 or a.get('ambiguous',True) or not tags[0] or not a.get('why'))
            if ambiguous:todo.append(i)
            items.append(dict(id=i,tags=tags,why=a.get('why') or '근거 부족',reason=a.get('reason',''),source=a.get('source',''),quote=a.get('quote',''),ambiguous=bool(ambiguous)))
        found=state.get('verified_details',{})
        for i,parts in found.items():
            for part in parts:
                table,cell=part['ref'].split(':')
                if g.amount(state['ts'][table],cell)!=part['won']:
                    raise ValueError('detail changed')
            checks.check_basis(state['basis_plan']['items'][i],parts,state['ts'])
        return dict(items=items,ranked=ranked,todo=sorted(set(todo)|set(found)),
                    pending=[i for i in todo if i not in found],found=found,stage=0,proposals={},trace=[])

    def search(s):
        state=g.explore(s)
        return state

    def sibling(parent, others, label, won, ref, scale):
        def core(text):
            return re.sub('매출액|매출|사업부문|사업부|부문|사업|판매|소계|제품|상품|기타|등','',g.flat(text))
        for n in others:
            if n['id']==parent['id']:continue
            if ref in n['refs']:return n
            key=core(n['name'])
            if len(key)>=2 and key in core(label) and abs(won-n['won'])*2<=scale:
                return n
        return None

    def verify(s):
        # A zero tag means unresolved theme. Validate the amount independently.
        result=dict(found=dict(s['found']))
        used={r['ref'] for parts in s['found'].values() for r in parts}
        failures={};excluded=[]
        for i in s['pending']:
            n=s['ctx']['parents'][i]
            a=next((r for r in s['decision']['answer'].get('items',[]) if r.get('id')==i),{})
            parts=[]
            try:
                for ref,label,tag in a.get('parts',[]):
                    key,cell=ref.split(':')
                    if cell not in s['decision']['shown'][key] or ref in used or ref in n['refs']:
                        raise ValueError('미제시 또는 중복 셀')
                    if geo(label) or re.search('내수|수출|해외매출|국내매출',label):
                        raise ValueError('지역·판매 경로 구분 제외')
                    won=g.amount(s['ts'][key],cell)
                    if won<=0:raise ValueError('양수 항목 미확보')
                    from table_search50 import SCALES
                    duplicate=sibling(n,s['ctx']['parents'],label,won,ref,SCALES.get(s['ts'][key].unit,1))
                    if duplicate:
                        excluded.append(dict(parent=i,ref=ref,label=label,won=won,belongs_to=duplicate['name']))
                        continue
                    parts.append(dict(ref=ref,label=label,won=won,tag=tag if g.valid_tag(tag) else 0,reason=a.get('why','')))
                if len(parts)<2 or len({r['ref'] for r in parts})!=len(parts):raise ValueError('독립 항목 2개 미확보')
                if str(a.get('scope','')).lower()!='full' or not a.get('why'):raise ValueError('범위 미확인')
                checks.check_basis(s['basis_plan']['items'][i],parts,s['ts'])
                if abs(sum(r['won'] for r in parts)-n['won'])*20>=n['won']:raise ValueError('세부 합계 오차 5% 이상')
            except (KeyError,ValueError,TypeError,ArithmeticError,AttributeError) as error:
                failures[i]=str(error)+' · '+str(a.get('why',''))
            else:
                result['found'][i]=parts
                used.update(r['ref'] for r in parts)
        return dict(found=result['found'],pending=list(failures),trace=s['trace']+[dict(stage=s['stage'],failed=failures,excluded=excluded,tables=s['decision']['opened'])])

    def setup():
        for c in codes:pipeline.recover(c)

    def parallel(fn):
        stop=threading.Event()
        def task(c):
            if stop.is_set():return
            try:return fn(c)
            except Exception as e:
                print('failed',c,type(e).__name__,str(e)[:95] if isinstance(e,(ValueError,KeyError)) else '',getattr(e,'status_code',None),getattr(e,'code',None),flush=True)
                if getattr(e,'status_code',None) in (401,403,429) or type(e).__name__=='APIConnectionError':stop.set()
                return None
        with ThreadPoolExecutor(max_workers=6) as pool:
            return list(pool.map(task,codes))


    class Review(g.Batch,total=False):
        verified_details:dict
        basis_plan:dict
        trace:list
        primary:list
        evidence:dict
        supplemental:dict

    def workflow(complete=True):
        app=g.StateGraph(Review)
        app.add_node('classify',classify)
        app.add_node('search',search)
        app.add_node('check',verify)
        app.add_node('revenue_basis',lambda s:dict(basis_plan=checks.plan(s['ctx'],s['ts'])))
        app.add_edge(g.START,'revenue_basis')
        app.add_edge('revenue_basis','classify')
        target='primary_choice' if complete else g.END
        app.add_conditional_edges('classify',lambda s:'search' if s['pending'] and s['ts'] else target)
        app.add_edge('search','check')
        app.add_conditional_edges('check',lambda s:'search' if s['pending'] and s['stage']<2 else target)
        if complete:
            import review_roles as roles
            app.add_node('primary_choice',roles.primary)
            app.add_node('secondary_review',roles.secondary)
            app.add_node('seal_rows',roles.close)
            app.add_conditional_edges('primary_choice',lambda s:'secondary_review' if any(r['ambiguous'] for r in s['primary']) else 'seal_rows')
            app.add_edge('secondary_review','seal_rows')
            app.add_edge('seal_rows',g.END)
        return app.compile()

    if __name__=='__main__':
        if basis_path:
            from theme_ledger import read_frozen
            from review_route_audit import EVIDENCE
            source=read_frozen(basis_path)
            if source['evidence']!=EVIDENCE or source['period']!='CFY2026dTQA' or not source.get('segment_first'):
                raise ValueError('wrong disclosure run')
            selected={r['c']:r for r in source['companies'] if r.get('selected') and r['ctx']['axis']=='SegmentsAxis'}
            skipped=[c for c in codes if c not in selected]
            codes=[c for c in codes if c in selected]
            g.P=ROOT/basis_path.name
            g.cache20=ROOT.parent/'api'/'roles'/basis_path.name
            for directory in (g.P,g.cache20):
                directory.mkdir(parents=True,exist_ok=True)
        else:
            setup()
        complete='--prepare' not in sys.argv
        app=workflow(complete)
        def execute(c):
            prepared=prepare_selected(selected[c]) if basis_path else prepare(c)
            result=app.invoke(dict(c=c,**prepared))
            print('done',c,len(result['todo']),result['stage'],flush=True)
            return result['final'] if complete else True
        outputs=parallel(execute)
        if not all(outputs):sys.exit(1)
        if complete and basis_path:
            print(freeze(Path('results/theme_sealed'),dict(basis=basis_path.name,skipped=skipped,
                companies=outputs,config=dict(period=source['period'],development=True,
                max_search=2,model='gpt-6-luna',detail_lt=5,company_lt=1,
                sample_sha=sha256(sample.read_bytes()).hexdigest(),
                code={p:sha256(Path(p).read_bytes()).hexdigest() for p in
                      ('run_review.py','review_roles.py','review_basis.py','revenue_checks.py','theme_ledger.py')}))))
        elif complete:
            from review_roles import publish
            print(publish(outputs,sample))
