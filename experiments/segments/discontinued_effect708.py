"""Paired regression on fixed 708-company DART batch selections, no model or evaluation data."""
from pipeline_paths import PIPELINE33, SEGMENTS, RESULTS, DART_XML
import csv, json, hashlib, io, re
from collections import Counter, defaultdict

def digest(b):
    return hashlib.sha256(b).hexdigest()

def frozen(f):
    b=f.read_bytes()
    assert digest(b)==f.stem.split('-')[-1]
    return json.loads(b)

d=PIPELINE33/'etf728_total_202609'
manifest=frozen(next(d.glob('verification-*')))
cohort={}
for fn in manifest['parts']:
    if fn.startswith('test'):continue
    z=frozen(d/fn)
    _,run,file,_=z['sources'][0]
    records=frozen(next((PIPELINE33/run).glob('config-*/'+file)))['results']
    for r in records:
        cohort[r['code']]=(r['receipt'],r['discontinued']['route'],run)
assert len(cohort)==708
base=SEGMENTS.parents[1]/'outputs'/'discontinued_audit_202609'
paths={}
for line in (base/'sha256.txt').read_text().splitlines():
    h,fn=line.split('  ',1)
    if 'discontinued_audit_202609' in fn:paths[fn.split(chr(92))[-1]]=h
def load_csv(name):
    b=(base/name).read_bytes()
    assert digest(b)==paths[name]
    return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
included={c for c,(_,route,_) in cohort.items() if route not in ('근거 미확인','기간 제외')}
selections={r['코드']:r for r in load_csv('companies.csv') if r['코드'] in cohort}
assert set(selections)==included
refs=defaultdict(list)
for cell in load_csv('cells.csv'):
    if cell['코드'] in included and cell['용도'] in ('사업부','제품','제품·서비스','공시 항목','조정'):
        refs[cell['코드']].append(cell)
from etf_tag_scan import jobs,scan,OUT,TABLES,Table,clean,reporting_unit,SCALES,won
from etf_tag_tables import company
from discontinued_scan import collect
from discontinued_review import reconcile

def get_notes(job):
    f=scan(job)
    scope,ref,_=company(f)
    h=reconcile(collect(f,probe=False))
    match=next((a for a in h['candidates'] if a['table']+':'+a['cell']==h['source']),None)
    return dict(sha=f['sha'],scope=scope,ref=ref,profit=h['profit'],note=match,issue=h['issue'])

def save(name,b,ext):
    p=OUT/'discontinued'/(name+'-'+digest(b)+ext)
    if p.exists():assert p.read_bytes()==b
    else:
        with p.open('xb') as fp:fp.write(b)
    print(p.name)
    return p

roster={j['stock']:j for j in jobs()}
for c in included:assert roster[c]['receipt']==cohort[c][0]
notes={c:get_notes(roster[c]) for c in sorted(included)}
config=dict(period='2026-09',source='DART XML',cohort=cohort,retries=0,model_calls=0,
            rule='one subtraction of absolute note amount if excess; half-unit per cell',
            code=digest(open(__file__,'rb').read()),inputs=paths)
save('effect708_notes',json.dumps(dict(config=config,notes=notes),ensure_ascii=False,sort_keys=True).encode(),'.json')

def test(c):
    y=selections[c];h=notes[c]; ref=h['ref'];note=h['note']
    assert y['접수번호']==cohort[c][0] and ref['won']==int(y['전사원'])
    n=note['won'] if note else None
    src=note['table']+':'+note['cell'] if note else ''
    kind=note.get('role','주석 XML') if note else ''
    result=[c,y['기업'],y['최종표'],h['profit'],n,kind,src,ref['won']]
    if not refs[c]:return result+[None]*8+['구성 미확보']
    b=(DART_XML/c/(cohort[c][0]+'.xml')).read_bytes()
    assert digest(b)==h['sha']
    xml=b.decode('utf-8-sig')
    addresses=[(a['주소'],a['용도']=='조정' and '중단' in a['항목']) for a in refs[c]]
    initial=json.loads(y['초기표처리'].replace("'",'"'))
    for op,addr,v in initial:
        if op=='excluded' and addr.split(':')[0]==y['최종표']:addresses.append((addr,False))
    assert len(set(a for a,_ in addresses))==len(addresses)
    wanted={a.split(':')[0] for a,_ in addresses}
    tabs={}
    for i,m in enumerate(TABLES.finditer(xml),1):
        if 'T'+str(i) not in wanted:continue
        t=Table(i,m[0],'',clean(xml[max(0,m.start()-1400):m.start()])[-330:],'')
        t.unit=reporting_unit(t)
        assert t.grid
        if not t.unit:
            u,=set(re.findall(r'단위\s*[:：]\s*(백만원|천원|억원|원)',t.text))
            t.unit=u
        tabs[t.id]=t
    ordinary=[];embedded=[]
    for addr,disc in addresses:
        tid,k=addr.split(':');t=tabs[tid];amt=won(t,k,t.unit)
        if '양수 연결조정' in y['추적메모'] and '연결조정' in t.cells.get(k.split('C')[0]+'C1',''):
            assert won(t,'R4C4',t.unit)-amt==won(t,'R6C4',t.unit)
            amt=-amt
        cell=(amt,SCALES[t.unit])
        if not disc:ordinary.append(cell)
        if tid==y['최종표'] or not disc:embedded.append(cell)
    def check(cells):
        gap=sum(v for v,s in cells)-ref['won']
        limit=sum(s for v,s in cells)+ref['scale']
        if 2*abs(gap)<=limit:return gap,0,gap,True
        if gap>0 and n and src not in dict(addresses) and 2*abs(gap-abs(n))<=limit+note['scale']:
            return gap,-abs(n),gap-abs(n),True
        return gap,0,gap,False
    a=check(ordinary);b=check(embedded)
    ok=abs(int(y['차이원']))<=float(y['반올림한도원'])
    assert ok
    return result+[*a,*b,'원표 조정 유지 후 추가 차감' if b[1] else '원표만으로 일치' if b[3] else '보류']

out=[test(c) for c in sorted(included)]
buf=io.StringIO(newline='')
w=csv.writer(buf)
w.writerow('코드 회사 최종표 중단손익원 매출후보원 출처유형 후보셀 전사원 전용처리제거차이 단순차감액 단순차감후차이 단순통과 원표조정유지차이 추가차감액 추가차감후차이 원표유지통과 판정'.split())
w.writerows(out)
save('effect708',buf.getvalue().encode('utf-8-sig'),'.csv')
print(len(out),Counter(r[-1] for r in out),sum(bool(r[3]) for r in out),sum(bool(r[4]) for r in out))
for r in out:
    if r[9] or r[13] or not r[11]:print(r)
