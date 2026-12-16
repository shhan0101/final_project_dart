"""Candidate scan and period checks, isolated from evaluation."""
from etf_universe import ROOT,XML,source,s
from period_gate import read,sha,statement,gate,scale,won,Grid,flat,clean,near
from table_search50 import Filing,SCALES,number
from route_replay import parse,classify
from verify_selected import verify
import re,sys,time
from concurrent.futures import ThreadPoolExecutor

SALE=re.compile(r'매출|영업수익|외부고객|수익|사업부문|보고부문')
EXCLUDE=re.compile(r'중단영업|중단사업|영업중단|매각.{0,60}제외|매각.{0,40}재작성')
BAD=re.compile(r'평균잔액|수주잔고|매출채권|계약잔액|생산능력|가격변동|수익률|연구개발비|영업이익률')
SIGNED=re.compile(r'(?:중단영업|중단사업|매각).{0,110}(?:제외|반영되지|재작성|미포함)|(?:제외|반영하지).{0,50}중단영업')
def context(f,t):
    nxt=f.tables.get('T'+str(int(t.id[1:])+1))
    more=nxt.text if nxt and nxt.section==t.section and len(nxt.text)<320 and len(nxt.grid)==1 else ''
    return flat(t.pre[-140:]+' '+t.post+' '+more)

def relevant(t):
    return SALE.search(t.text[:1100]+t.pre[-95:]) and not BAD.search(t.text[:130]) and not (t.ctx and not any(c.startswith('CFY') for c in t.ctx))
def evidence(f):
    notes=[]
    for t in f.tables.values():
        txt=flat(t.text[:480]+' '+t.post)
        if EXCLUDE.search(txt) and SALE.search(txt):
            p=EXCLUDE.search(txt).start()
            notes.append([t.id,txt[max(0,p-70):p+130]])
    for k,(_,txt,_,_) in f.sections.items():
        for m in re.finditer(r'.{0,70}(?:중단영업|영업중단|매각절차).{0,110}',flat(txt)):
            if SALE.search(m[0]) or SIGNED.search(m[0]):notes.append([k,m[0]])
    return notes[:10]

def scan(f,d,choice,memory,prior,period='q3'):
    cum='HYA' if period=='half' else 'TQA'
    c=d['code'];n=d[period];first=choice['table_id']
    assert choice['sha']==f.sha and n==choice['receipt']
    ids=list(memory['selection_input']['pages'])
    ids=list(dict.fromkeys([first,*ids]))
    notes=evidence(f)
    explicit=[t.id for t in f.ranked if relevant(t) and SIGNED.search(context(f,t))]
    both=[t.id for t in f.ranked if '계속영업과중단영업합계' in flat(t.text[:220])]
    order=list(dict.fromkeys([*explicit, *ids, *[t.id for t in f.ranked if relevant(t)][:18]]))
    a=dict(code=c,receipt=n,company=d['name'],sha=f.sha,first=first,notes=notes,explicit=explicit,mixed=both,trace=[],order=order,state='검토',rows=[])
    saved=ROOT.parent/'holdout100/routing/verified'/(c+'.json')
    old=read(saved) if period=='q3' and saved.exists() else None
    preferred=old['table'] if old and old['table'] else first
    if old:assert old['sha']==f.sha
    att=list(dict.fromkeys([preferred,*explicit,*ids,*order]))
    count=0
    for k in att:
        if k not in f.tables:continue
        t=f.tables[k]
        if k!=preferred and not relevant(t):continue
        if k not in explicit and count>=4:continue
        try:
            if old and k==preferred and old['table']:v=old
            else:
                kind=classify(t)
                if kind not in ('후보','교차표'):continue
                count+=1
                _,cells,_=parse(t,kind)
                v=verify(t,cells)
            if not v['cells']:raise ValueError(v.get('reason') or '금액 없음')
            res=gate(f,dict(v,code=c,receipt=n,table=k),order,prior)
            a['statement']=res['statement']
            a['trace'].append([k,' / '.join(res['steps'])])
            if not a['statement'].get(cum):break
            if not res['rows']:continue
            tid=res['table']
            if tid in both or BAD.search(f.tables[tid].text[:130]):continue
            if tid!=k and '매각 제외 명시 표' not in res['steps'] and '계층별 소계 재추출' not in res['steps']:continue
            scopes=re.findall(r'(연결|별도)(?:재무제표)?기준',flat(f.tables[tid].pre[-140:]))
            if scopes and scopes[-1]=='별도' and res['statement']['scope']=='연결':continue
            flags=v['flags'] if k==tid else []
            a.update(res,state='Python 누적 확인',flags=flags,method=' / '.join(res['steps']))
            if tid in explicit:a['notice']=context(f,f.tables[tid])
            break
        except (KeyError,ValueError,IndexError,StopIteration,ArithmeticError,AttributeError) as exc:
            a['trace'].append([k,str(exc)[:80] or '구조 미지원'])
    if not a['rows']:
        try:
            res=gate(f,dict(code=c,receipt=n,table='',cells=[],state='',flags=[]),order,prior)
            a['statement']=res['statement']
            if res['rows'] and res['table'] not in both:
                a.update(res,state='Python 누적 확인',flags=[],method=' / '.join(res['steps']))
        except (KeyError,ValueError,IndexError,StopIteration,ArithmeticError):pass
    if 'statement' not in a:a['statement']=statement(c,n)
    if not a['rows']:a['reason']='누적 기준 없음' if not a['statement'].get(cum) else '누적 일치 표 미확보'
    return a

def one(d):
    c=d['code'];path=ROOT/'python'/(c+'.json')
    if path.exists():return
    p,m=source(c)
    if not p:return
    choice=read(p)
    if choice.get('pending'):return
    try:
        if choice.get('error'):raise RuntimeError(choice['error'])
        f=Filing(c,d['q3'])
        a=scan(f,d,choice,read(m),prior)
    except Exception as e:
        a=dict(code=c,company=d['name'],receipt=d['q3'],state='오류',error=type(e).__name__+' '+str(e)[:110],rows=[])
        print(c,a['error'],flush=True)
    s.save(path,a)
if __name__=='__main__':
    (ROOT/'python').mkdir(exist_ok=True)
    u=read(ROOT/'universe.json')
    prior={c:d['half'] for c,d in u.items() if 'half' in d}
    for rnd in range(100 if '--follow' in sys.argv else 1):
        pending=[d for c,d in u.items() if 'q3' in d and not (ROOT/'python'/(c+'.json')).exists()]
        if not pending:break
        with ThreadPoolExecutor(4) as pool:list(pool.map(one,pending))
        if '--follow' in sys.argv:time.sleep(3)
    print('done',len(list((ROOT/'python').glob('*.json'))))
