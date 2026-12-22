"""Read-only recheck of the frozen 828-company run. Python standard library, no model."""
from pipeline_paths import DART_XML
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import re,sys,os,html,json,hashlib,csv
from collections import defaultdict,Counter
from decimal import Decimal
from axis828_report import SEG,PROD,SC,ADJ,AXES,SCALE,OUT,DOC,digest,tags

ROOT=DART_XML
DEST=OUT/'review'
DEST.mkdir(exist_ok=True)
def guard(event,args):
    if event in ('socket.connect','socket.getaddrinfo'):raise PermissionError('offline')
    if event!='open' or not isinstance(args[0],str):return
    p=Path(os.path.abspath(args[0]))
    if p.is_relative_to(OUT.resolve()) or p.is_relative_to(DOC.resolve()):return
    if p.is_relative_to(ROOT) and p.suffix=='.xml':return
    if p.is_relative_to(OUT.resolve().parent) or p.suffix.lower() in {'.xlsx','.xls','.db','.sqlite','.csv','.xml','.xbrl','.jsonl','.env'}:raise PermissionError(p)
sys.addaudithook(guard)

def txt(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]*>',' ',s)).split())
def compact(s):return re.sub(r'\s+','',s)
def won(s,unit):
    v=compact(s).replace(',','').replace('△','-').replace('−','-')
    v=re.sub(r'(?<=\d)\([$￥¥][\d.]+\)$','',v)
    v=re.sub(r'\([0-9.]+%\)$','',v)
    if v in ('-','–','—'):return 0
    if v.startswith('(') and v.endswith(')'):v='-'+v[1:-1]
    if not re.fullmatch(r'-?\d+(?:\.\d+)?',v):return None
    return int(Decimal(v)*SCALE[unit])
def pos(key):return tuple(map(int,re.findall(r'\d+',key)))
class Grid:
    def __init__(self,m,s):
        self.cells={}
        self.meta={}
        self.refs={}
        self.line=s.count('\n',0,m.start())+1
        self.pre=txt(s[max(0,m.start()-1400):m.start()])[-250:]
        self.units=re.findall(r'단위[:：]?(백만원|천원|억원|원)',compact(self.pre+txt(m[0][:650])))
        self.unit=self.units[-1] if self.units else ''
        for y,row in enumerate(re.findall(r'<TR\b[^>]*>(.*?)</TR>',m[0],re.S),1):
            x=1
            for node in re.finditer(r'<(TD|TH|TE)\b([^>]*?)(?:/>|>(.*?)</\1>)',row,re.S):
                while (y,x) in self.refs:x+=1
                key=f'R{y}C{x}'
                attrs=dict(re.findall(r'(\w+)="([^"]*)"',node[2]))
                self.cells[key]=txt(node[3] or '')
                self.meta[key]=attrs
                for i in range(y,y+min(int(attrs.get('ROWSPAN',1)),500)):
                    for j in range(x,x+min(int(attrs.get('COLSPAN',1)),500)):
                        self.refs[i,j]=key
                x+=1
    def paths(self,key):
        y,x=pos(key)
        def words(coords):
            result=[]
            for k in dict.fromkeys(self.refs.get(a) for a in coords):
                v=self.cells.get(k,'')
                if v and not re.fullmatch(r'[0-9,().%△\- ]+',v) and len(v)<160:
                    result.append((k,v))
            return result
        return words([(i,x) for i in range(1,y)]),words([(y,j) for j in range(1,x)])
    def heading(self,key):
        y,x=pos(key)
        return '/'.join(dict.fromkeys(self.cells.get(self.refs.get((i,x)),'') for i in range(1,min(y,5))))

def scan(job):
    d,fs,ids=job
    c=d['code']
    p=ROOT/c/(d['receipt']+'.xml')
    raw=p.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==d['sha'],c
    s=raw.decode('utf-8-sig')
    isxml=not any(d['seen'].values()) and any(d['xml'].values())
    if isxml:
        assert not re.search(r'ACONTEXT="[^"]*_(SegmentsAxis|ProductsAndServicesAxis)_',s)
        ids.update(o['table'] for a in AXES for o in d['xml'][a])
    ids.update(f['table'] for f in fs)
    tabs={'T'+str(i):Grid(m,s) for i,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',s,re.S),1) if 'T'+str(i) in ids}
    assert set(tabs)==ids
    for f in fs:
        t=tabs[f['table']]
        k=f['cell']
        meta=t.meta[k]
        assert meta['ACONTEXT']==f['ctx'] and meta['ACODE']==f['code']
        unit=next(u for u,v in SCALE.items() if v==f['scale'])
        assert won(t.cells[k],unit)==f['won']
        f.update(line=t.line,unit=unit,original=t.cells[k],path=t.paths(k),unit_ok=t.unit==unit,
            neg=meta.get('ANEGATED',''),dec=meta.get('ADECIMAL',''))
    extra=[]
    if isxml:
        for a in AXES:
            for o in d['xml'][a]:
                t=tabs[o['table']]
                errors=[]
                entries=[]
                seen=set()
                for r in o['rows']:
                    k=r['value']
                    label=r['label']
                    if k in seen:errors.append('중복')
                    seen.add(k)
                    if t.meta[k].get('ACONTEXT') or t.meta[k].get('ACODE'):errors.append('태그')
                    name=t.cells.get(label,'')
                    amount=won(t.cells[k],o['unit'])
                    if amount is not None and r.get('sign') and re.search('내부거래제거|내부거래차감',compact(name)):amount=-abs(amount)
                    if amount!=r['krw']:errors.append('금액')
                    if compact(name)!=compact(r['name']):errors.append('항목명')
                    entries.append(dict(name=name,label=label,key=k,raw=t.cells[k],won=amount,
                        lh=t.heading(label),vh=t.heading(k),paths=t.paths(k)))
                total=sum(e['won'] or 0 for e in entries)
                if abs(total-d['st']['TQA'])*2>len(entries)*SCALE[o['unit']]:errors.append('합계')
                first=min(pos(e['key'])[0] for e in entries)
                lead=' '.join(v for k,v in t.cells.items() if pos(k)[0]<first)
                units=re.findall(r'단위[:：]?(백만원|천원|억원|원)',compact(lead))
                if (units[-1] if units else t.unit)!=o['unit']:errors.append('단위')
                extra.append(dict(axis=a,method=o['method'],table=o['table'],line=t.line,pre=t.pre,header=o['header'],
                    unit=o['unit'],entries=entries,total=total,errors=errors,lead=lead[-320:]))
    return dict(code=c,facts=fs,xml=extra)
def load():
    assert digest(OUT/'checks.json')=='cbed0477ef531cfe384b5772dd56f4e9342f004c47ac30029f69fef5de907286'
    assert digest(OUT/'evidence.jsonl')=='c5f2ff5cf557ad34d5590d0528698cd951c9cda2e25b7314f5ef206e81d2d03b'
    return {x['code']:x for x in json.loads((OUT/'checks.json').read_text(encoding='utf8'))}
def gather():
    data=load()
    jobs=[]
    for line in (OUT/'evidence.jsonl').read_text(encoding='utf8').splitlines():
        x=json.loads(line);d=data[x['code']]
        if d['state']!='확인':continue
        fs=[f for f in tags(x) if SEG in f['dims'] or set(f['dims'])=={SC} and f['dims'][SC] in ADJ]
        if not d['axes'][SEG]['hits']:fs=[]
        if fs or not any(d['seen'].values()) and any(d['xml'].values()):
            jobs.append((d,fs,set()))
    with ProcessPoolExecutor(8) as pool:
        out=list(pool.map(scan,jobs))
    assert len(out)==535
    (DEST/'reread.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf8')
    print(len(out),sum(len(d['facts']) for d in out),sum(len(d['xml']) for d in out))
if __name__=='__main__':gather()
