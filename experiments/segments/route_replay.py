"""Offline experiment. Only XML and cached candidate IDs enter the router."""
import re,csv,hashlib
from copy import copy
from pathlib import Path
from collections import Counter
from table_search50 import Filing,number,flat,SCALES
from extract_selected import Grid,extract,valid
from select_only50 import read,save
from verify_selected import checked_output

BASE=Path('results/holdout100')
OUT=BASE/'routing'
TOTAL=r'^(?:매출총계|매출합계|총합계|연결합계|연결후금액|합계|부문합계|부문의합계합계|지역합계)(?:\(.*\))?$'
def classify(t):
    g=Grid(t)
    labels={g.val(k) for k in t.cells}
    if g.h<2:return '설명문'
    if labels & {'지역','지역별','국가별','본사소재지국가','고객별','주요고객'}:
        for line in t.grid:
            words=re.findall(r'R\d+C\d+=([^ ]+)',line)
            if ('부문' in labels and len({w for w in words if words.count(w)>1 and re.search('[가-힣]',w) and w not in ['부문','합계','3개월','누적','보고부문']})>=2):
                return '교차표'
        return '지역·고객 전용'
    return '후보'

def normalized(t):
    u=copy(t)
    _=t.grid
    u.cells=dict(t.cells)
    for k,x in t.cells.items():
        m=re.fullmatch(r'([\d,]+)\s*\(\s*[\d.]+%\s*\)',x)
        if m:u.cells[k]=m[1]
    if not t.unit:
        m=re.search(r'단위[:：]([^)]{1,45})\)',flat(t.pre))
        units=re.findall('백만원|천원|억원|원',m[1]) if m else []
        if len(units)==1 and '금액' in t.text:u.unit=units[0]
    return u

def check(t,rows):
    g=Grid(t)
    points=[tuple(map(int,re.findall(r'\d+',v))) for _,v in rows]
    ys={y for y,x in points};xs={x for y,x in points}
    if len(xs)==1:
        x=next(iter(xs))
        options=[g.at(i,x) for i in g.rows if any(re.match(TOTAL,g.val(k)) for k in g.left(i,x))]
    elif len(ys)==1:
        y=next(iter(ys))
        options=[g.at(y,j) for j in g.cols if g.current(g.at(y,j)) and any(re.match(TOTAL,g.val(k)) or g.val(k)=='기업전체합계' for k in g.head(y,j)[-2:])]
        if len(options)>1:
            options=[k for k in options if any(g.val(h) in ('부문의합계합계','기업전체합계','지역합계') for h in g.head(y,int(k.split('C')[1])))]
    else:return '합계 미확인'
    options=[k for k in options if valid(g.val(k))]
    if not options:return '합계 미확인'
    total=options[-1]
    if any(v==total for _,v in rows):return '합계 중복'
    amount=sum(number(t.cells[v]) for _,v in rows)
    return '표내 일치' if abs(amount-number(t.cells[total]))*2<=len(rows)+1 else '표내 불일치'

def parse(t,kind):
    u=normalized(t)
    if not u.unit:raise ValueError('단위 미상')
    g=Grid(u)
    rows=[]
    if kind=='교차표':
        y=next(i for i in g.rows if g.val(g.at(i,1)).startswith('외부고객'))
        for x in g.cols:
            v=g.at(y,x)
            if not valid(g.val(v)) or not g.current(v):continue
            path=g.head(y,x)
            if not any(g.val(k)=='부문' for k in path):continue
            label=[k for k in path if g.val(k) not in ('3개월','누적')][-1]
            rows.append((label,v))
    elif '부문명' in [g.val(g.at(i,1)) for i in g.rows] and '수익' in u.pre:
        y=next(i for i in g.rows if g.val(g.at(i,1))=='부문명')
        x=next(j for j in g.cols if g.val(g.at(y+1,j))=='누적' and '당' in g.val(g.at(y,j)))
        rows=[(g.at(i,1),g.at(i,x)) for i in range(y+2,g.h+1) if not re.match(TOTAL,g.val(g.at(i,1)))]
    elif any(g.val(g.at(i,1))=='외부고객으로부터의매출액' for i in g.rows):
        y=next(i for i in g.rows if g.val(g.at(i,1))=='외부고객으로부터의매출액')
        rows=[(g.at(1,j),g.at(y,j)) for j in g.cols if j>1 and not re.match(TOTAL,g.val(g.at(1,j))) and '조정' not in g.val(g.at(1,j))]
    elif g.val(g.at(2,1))=='구분' and g.val(g.at(2,2))=='매출액' and '3분기' in g.val(g.at(1,1)):
        rows=[(g.at(i,1),g.at(i,2)) for i in range(3,g.h+1) if not re.match(TOTAL,g.val(g.at(i,1)))]
    else:
        if '수량' in u.text and '금액' in u.text:
            for k in u.cells:
                if g.val(k)=='수량':u.cells[k]='비율'
        for k,x in u.cells.items():
            if flat(x)=='계속영업과중단영업합계' and '계속영업' in g.val(g.at(1,2)):u.cells[k]=''
        if '매출액(비율)' in flat(u.text) or '매출액(비중)' in flat(u.text):
            for k in u.cells:
                if '매출액' in g.val(k):u.cells[k]=re.sub(r'\((비율|비중)\)','',u.cells[k])
        if '매출합계' in flat(u.text) or '매출총계' in flat(u.text):
            for k in u.cells:
                if re.match(TOTAL,g.val(k)):u.cells[k]='합계'
        extracted=extract(u)['extracted']
        rows=[(r['label'],r['value']) for r in extracted if not re.match(TOTAL,g.val(r['label'])) and not g.val(r['label']).endswith('소계')]
    if not rows or len({v for l,v in rows})!=len(rows):raise ValueError('중복 또는 빈 셀')
    if any(not g.val(l) or re.search(r'분기|^금액$|^매출액$|^제\d+기|^구분$',g.val(l)) for l,v in rows):raise ValueError('명칭 오류')
    status=check(u,rows)
    cells=[dict(label=l,value=v,name=t.cells[l],raw=t.cells[v],krw=int(number(u.cells[v])*SCALES[u.unit])) for l,v in rows]
    return status,cells,u.unit

def route(f,first,ids):
    seen=[];trace=[]
    for tid in dict.fromkeys([first,*ids]):
        if tid not in f.tables:continue
        t=f.tables[tid]
        kind=classify(t)
        if kind not in ('후보','교차표'):
            trace.append([tid,kind]);continue
        if tid!=first and (not re.search('매출|수익',t.text+t.pre[-60:]) or re.search('매출채권|영업이익률|생산실적|수주잔고',t.text[:180])):continue
        if len(seen)>=3:break
        seen.append(tid)
        try:
            status,cells,unit=parse(t,kind)
            trace.append([tid,status])
            if status=='표내 일치' or (tid==first and status=='합계 미확인' and kind!='교차표'):
                return dict(table=tid,status=status,cells=cells,unit=unit,trace=trace,**checked_output(t,cells))
        except (ValueError,KeyError,IndexError,StopIteration,ArithmeticError) as exc:
            trace.append([tid,str(exc) or '구조 미지원'])
    return dict(table='',status='검토 필요',cells=[],trace=trace,next_state='직접 검토',verified_cells=[])
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    manifest={}
    with (BASE/'sample.csv').open(encoding='utf-8-sig') as stream:
        for c,name,n in csv.reader(stream):
            fn=c+'.json'
            first=read(BASE/'choices'/fn)['table_id']
            ids=read(BASE/'memory'/fn)['selection_input']['pages']
            f=Filing(c,n)
            result=route(f,first,ids)
            save(OUT/fn,dict(code=c,company=name,receipt=n,first=first,**result))
            manifest[c]=hashlib.sha256((OUT/fn).read_bytes()).hexdigest()
    save(OUT/'manifest.json',manifest)
