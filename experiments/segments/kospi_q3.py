"""Offline DART only. No benchmark or inference API is used by the workers."""
import os,sys,json,hashlib,time,subprocess,tempfile
from pathlib import Path
root=Path('results/etf_q3_gate').resolve()
xml=Path('../../dart_xml_20261212/main').resolve()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf8'))
def worker(work,i,count):
    seen=set();denied=[]
    def audit(event,args):
        if event=='socket.connect':
            denied.append('network');raise PermissionError('offline')
        if event!='open' or not isinstance(args[0],str):return
        p=Path(os.path.abspath(args[0]))
        if p.is_relative_to(work) or p==root/'universe.json':return
        if p.is_relative_to(xml) and p.suffix=='.xml':seen.add(p.stem);return
        if p.is_relative_to(root.parent) or p.suffix.lower() in {'.xlsx','.xls','.csv','.sqlite','.db','.jsonl'}:
            denied.append(str(p));raise PermissionError(p)
    sys.addaudithook(audit)
    import sample200_replay as run
    from q3_detail import supplement,detail
    run.base=run.prev.base=run.scan.ROOT=work
    u=read(work/"universe.json")
    for c in sorted(u)[i::count]:
        d=u[c]
        if not d.get('q3'):
            a=dict(company=d['name'],code=c,rows=[],reason='9월 분기 XML 없음')
        else:
            n=d['q3']
            st=supplement(c,n,run.prev.statement(c,n),xml)
            if not st.get('TQA'):
                a=dict(code=c,company=d['name'],receipt=n,statement=st,sha=sha(xml/c/(n+'.xml')),rows=[],reason='3분기 누적 매출 미확보')
                save(work/'first'/(c+'.json'),a);save(work/'output'/(c+'.json'),a);continue
            f=run.scan.Filing(c,n,extra_revenue=True)
            a=dict(code=c,company=d['name'],receipt=n,statement=st,sha=f.sha,rows=[])
            r=run.recover(a)
            a['hit_count']=len(r['hits'])
            from q3_detail import choose
            best=choose(f,st,r['options'])
            if best:a.update(best)
            if not a['rows'] and st.get('TQA'):
                for hit in r['hits']:
                    t=f.tables[hit['table']]
                    if '영업부문' not in hit['title'] or '부문간제거' not in run.scan.flat(t.text):continue
                    kind=run.scan.classify(t)
                    if kind not in ('후보','교차표'):continue
                    try:v=run.scan.verify(t,run.scan.parse(t,kind)[1])
                    except (KeyError,ValueError,IndexError,StopIteration,ArithmeticError,AttributeError):continue
                    if v['state']=='표내 일치' and not v['flags'] and run.scan.near(v['cells'],v['unit'],st['TQA']) and not run.scan.near(v['cells'],v['unit'],st.get('TQQ')):
                        a.update(scope='사업부',rows=v['cells'],amount=v['amount'],unit=v['unit'],table=t.id,method='영업부문 주석 연결조정 검산')
                        break
            run.s.save(work/'first'/(c+'.json'),a)
            if not a['rows'] and a['statement'].get('TQA'):
                f=run.scan.Filing(c,a['receipt'],extra_revenue=True)
                b=run.scan.scan(f,d,dict(table_id='NONE',sha=f.sha,receipt=a['receipt']),dict(selection_input=dict(pages={})),{},period='q3')
                if b['rows']:a=b
            if len(a['rows'])<=1:
                extra=detail(f,st)
                if extra and (not a['rows'] or len(extra['rows'])>1):a.update(extra)
                elif a['rows'] and run.scan.flat(a['rows'][0]['name']) in ('연결실체,영업부문','연결실체','전사','영업부문','매출액','합계'):
                    a=dict(code=c,company=d['name'],receipt=n,statement=st,sha=f.sha,rows=[],notice='전사 총액만으로 부문 인정 불가')
        run.s.save(work/'output'/(c+'.json'),a)
    save(work/f'worker{i}.json',dict(receipts=sorted(seen),denied=denied))
    assert not denied
def main():
    started=time.monotonic()
    import csv
    def load(p):
        with open(p,encoding='utf-8-sig') as fp:return list(csv.DictReader(fp))
    u={r['code']:dict(code=r['code'],name=r['name']) for r in load('results/kospi_members.csv')}
    for r in load(xml.parent/'xml_index.csv'):
        c=r['종목코드']
        if c in u and r['결산기']=='2026.09' and r['종류']=='분기' and r['구분']=='본문' and (xml.parent/r['경로']).exists():
            u[c]['q3']=max(u[c].get('q3',''),r['접수번호'])
    assert len(u)==828 and all(set(d)<=set('code name q3 half annual q1 other'.split()) for d in u.values())
    work=Path(tempfile.mkdtemp(prefix='kospi_q3_',dir=root))
    for k in ['first','output']:(work/k).mkdir()
    save(work/'universe.json',u)
    print(work,flush=True)
    count=4
    jobs=[subprocess.Popen([sys.executable,'-X','utf8',__file__,str(work),str(i),str(count)],stdout=subprocess.DEVNULL) for i in range(count)]
    statuses=[j.wait() for j in jobs]
    assert not any(statuses),statuses
    logs=[read(work/f'worker{i}.json') for i in range(count)]
    seen=set().union(*(set(x['receipts']) for x in logs))
    assert all(not x['denied'] for x in logs) and all(d['q3'] in seen for d in u.values() if 'q3' in d)
    frozen={c:sha(work/'output'/(c+'.json')) for c in u}
    save(work/'manifest.json',frozen)
    audit=dict(universe=len(u),q3=sum('q3' in d for d in u.values()),xml_read=len(seen),blocked_attempts=0,api_calls=0,seconds=round(time.monotonic()-started,2),manifest_sha256=sha(work/'manifest.json'))
    save(work/'isolation.json',audit)
    print(audit,flush=True)

if __name__=='__main__':
    if len(sys.argv)==4:worker(Path(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]))
    else:main()




