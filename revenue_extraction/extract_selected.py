"""Only a selected XML Table enters the numeric parser. No LLM, no benchmark."""
import re
from collections import defaultdict
from table_search50 import number,flat,SCALES

ADJ=r'조정|제거|내부거래|미배분|부문간수익'
TOTAL=r'^(?:단순|연결|총)?(?:합계|소계|계)(?:\(|$)|^(?:부문의?|제품과용역|기업전체)합계'
METRIC=r'^(?:순매출액|총매출액|매출액(?:및기타(?:영업)?수익)?|영업수익|수익(?:\(매출액\))?|매출|외부고객으로의매출)$'

def valid(s):
    try:number(s);return True
    except ValueError:return False

class Grid:
    def __init__(self,t):
        self.t=t
        self.h=len(t.grid)
        self.pos={}
        for k,v in t.cells.items():
            y,x=map(int,re.findall(r'\d+',k))
            m=t.meta[k]
            for i in range(y,y+min(int(m.get('ROWSPAN',1)),self.h)):
                for j in range(x,x+min(int(m.get('COLSPAN',1)),500)):
                    self.pos[i,j]=k
        self.w=max(j for i,j in self.pos)
        self.cols=range(1,self.w+1)
        self.rows=range(1,self.h+1)
    def at(self,y,x):return self.pos.get((y,x),'')
    def val(self,k):return flat(self.t.cells.get(k,''))
    def path(self,keys):
        return [k for k in dict.fromkeys(keys) if self.val(k) and not valid(self.val(k))]
    def head(self,y,x):
        return self.path(self.at(i,x) for i in range(1,y)
            if not re.search('주요고객|대한기술|주요사업|매입원가|내부매출|매출액$',self.val(self.at(i,1))))
    def left(self,y,x):return self.path(self.at(y,i) for i in range(1,x))
    def current(self,k):
        m=self.t.meta[k].get('ACONTEXT','')
        return not (m.startswith('PFY') or 'dHYQ' in m or ('dTQQ' in m and any('dTQA' in c for c in self.t.ctx)))

def metric(g):
    ranks=[]
    for y in g.rows:
        for x in g.cols:
            k=g.at(y,x)
            s=re.sub('^[가-힣][.]','',g.val(k))
            if not re.match(METRIC,s):continue
            keys=[g.at(y,j) for j in g.cols if j>x and valid(g.val(g.at(y,j)))]
            if not keys:continue
            rank=5 if s in ('순매출액','외부고객으로의매출') else 1 if s=='총매출액' else 3
            ranks.append((-rank,y,x,k))
    if not ranks:return None
    _,y,x,k=min(ranks)
    # A business-description total followed by its breakdown is vertical.
    if g.val(g.at(1,1))=='구분' and g.val(g.at(1,2))=='연결':return None
    return y,x,k

def segment_axis(g,items):
    """Each item is an amount and its complete merged hierarchy."""
    out=[]
    for value,path in items:
        labels=[(k,g.val(k)) for k in path if g.val(k) not in ('3개월','누적','당분기','당반기')]
        if not labels:continue
        if any('중단영업' in s for _,s in labels):continue
        if any(s in ('지역','지역별','국가별','주요고객') for _,s in labels):
            raise ValueError('사업부 대신 지역 또는 고객 기준 표 선택')
        if any('부문의합계합계'==s for _,s in labels) and len(labels)>1:
            # When each segment has a local net total, use that cell only.
            parents=[k for k,s in labels if s!='부문' and not re.match(TOTAL,s)]
            if parents and not any(s=='부문합계' for _,s in labels):
                out.append((parents[-1],value,'매출'))
            continue
        if any(s in ('외부매출액','연결조정') for _,s in labels) and '외부매출액' in flat(g.t.text) and '부문의합계합계' in flat(g.t.text):continue
        adjustments=[k for k,s in labels if re.search(ADJ,s)]
        k,s=labels[-1]
        if re.match(TOTAL,s) or s.endswith('소계'):
            if adjustments:out.append((adjustments[-1],value,'조정합계'))
            continue
        if s in ('부문','영업부문','보고부문','제품과용역'):continue
        out.append((k,value,'조정' if adjustments else '매출'))
    has_adj=any(kind=='조정' for _,_,kind in out)
    return [(l,v,'조정' if kind=='조정합계' else kind) for l,v,kind in out if kind!='조정합계' or not has_adj]

def business(g):
    # Choose the current-period amount column from the header, never a percentage.
    first=next(y for y in g.rows if any(valid(g.val(g.at(y,x))) for x in g.cols))
    headers={x:''.join(map(g.val,g.head(first,x))) for x in g.cols}
    possible=[x for x,s in headers.items() if re.search('분기|매출액|금액|누적',s)
              and not re.search('비율|비중|%|영업이익|총자산|202[0-5]년|3개월',s)]
    if not possible:raise ValueError('당기 금액 열 불명')
    col=possible[0]
    groups=defaultdict(list)
    for y in range(first,g.h+1):
        value=g.at(y,col)
        if not valid(g.val(value)):continue
        path=g.left(y,col)
        if not path:continue
        key=path[0]
        s=g.val(key)
        if re.match(TOTAL,s) or s in ('영업수익','매출액') or '합계(' in s:continue
        groups[key].append((y,path,value))
    data=[]
    for key,entries in groups.items():
        kind='조정' if re.search(ADJ,g.val(key)) else '매출'
        # Prefer the parent's own subtotal over domestic/export detail.
        totals=[e for e in entries if len(e[1])>1 and re.search(r'^(계|합계|소계)$|부문합계\(',g.val(e[1][1]))]
        sub=[e for e in entries if len(e[1])>2 and g.val(e[1][-1])=='소계']
        if sub and totals and abs(sum(number(g.val(e[-1])) for e in sub)-number(g.val(totals[-1][-1])))<=len(sub)/2:
            data.extend((path[1],v,kind) for y,path,v in sub)
            continue
        if totals:entries=totals[-1:]
        elif any(g.val(e[1][-1]) in ('계','소계','합계') for e in entries):
            entries=[e for e in entries if g.val(e[1][-1]) in ('계','소계','합계')]
        for y,path,v in entries:
            label=key
            if len(path)>1 and re.search(r'㈜|\(주\)',g.val(key)) and len(entries)>1 and headers[1]=='구분':
                label=path[1]
            data.append((label,v,kind))
    return data

def extract(t):
    g=Grid(t)
    if any(g.val(k) in ('지역','국가별','고객별','주요고객','지역별') for k in t.cells):
        raise ValueError('사업부 대신 지역 또는 고객 기준 표 선택')
    if not t.unit:raise ValueError('단위 없음')
    axis=metric(g)
    if axis:
        y,x,k=axis
        pairs=[(g.at(y,j),g.head(y,j)) for j in g.cols if j>x and valid(g.val(g.at(y,j))) and g.current(g.at(y,j))]
        raw=segment_axis(g,pairs)
        layout='가로형'
        basis='외부매출' if '외부고객' in g.val(k) else '공시매출'
    elif t.section.startswith('N'):
        pairs=[]
        for y in g.rows:
            for x in g.cols:
                value=g.at(y,x)
                if not valid(g.val(value)) or not g.current(value):continue
                if any(re.match(METRIC,g.val(k)) for k in g.head(y,x)):
                    pairs.append((value,g.left(y,x)));break
        raw=segment_axis(g,pairs)
        layout='세로형 주석'
        basis='공시매출'
    else:
        raw=business(g)
        layout='세로형 본문'
        basis='공시매출'
    if not any(kind=='매출' for _,_,kind in raw):raise ValueError('매출 행 없음')
    cells=[]
    seen=set()
    for l,v,kind in raw:
        if v in seen:raise ValueError('금액 셀 중복')
        seen.add(v)
        amount=number(t.cells[v])*SCALES[t.unit]
        if amount!=int(amount):raise ValueError('원 미만')
        cells.append(dict(table=t.id,label=l,value=v,kind=kind,name=t.cells[l],raw=t.cells[v],unit=t.unit,
                          krw=int(amount),context=t.meta[v].get('ACONTEXT','')))
    if any(k['kind']=='조정' for k in cells):basis='조정포함'
    period='당분기' if t.ctx and all('TQQ' in s for s in t.ctx) else '누적'
    hint=flat(t.pre[-120:]+t.text[:150])
    scope='연결' if t.section.startswith('N') or '연결' in hint or re.search('연결조정|내부거래제거',flat(t.text)) else '별도' if '별도' in hint else '불명'
    return dict(extracted=cells,layout=layout,basis=basis,period=period,scope=scope)

def single_segment(f,ids):
    """2026Q3 fallback. Require two independent candidate tables and explicit scope."""
    names=[]
    amounts=[]
    def full(s):
        return bool(re.fullmatch(r'100(?:\.0+)?%?',s))
    for tid in ids:
        t=f.tables[tid]
        if not t.section.startswith('II'):continue
        g=Grid(t)
        head={g.val(g.at(1,x)):x for x in g.cols}
        if '사업부문' in head and '매출비중' in head and g.h==2:
            l=g.at(2,head['사업부문'])
            p=g.at(2,head['매출비중'])
            name=g.val(l)
            text=flat(f.sections[t.section][1][:500])
            if name and full(g.val(p)) and re.search(r'연결.{0,30}'+re.escape(name)+r'사업부문(?:총)?(?:1개|한개|단일)',text):
                names.append((t,l,p,name))
        if not {'품목','매출액','비율'}<=head.keys() or g.h!=3 or not t.unit:continue
        note=flat(t.post)
        if '연결재무제표' not in note or not re.search(r'2026[./-]0?1[./-]0?1[~∼-]2026[./-]0?9[./-]30',note):continue
        v=g.at(2,head['매출액'])
        total=g.at(3,head['매출액'])
        if (g.val(g.at(3,1)) not in ('합계','계') or not full(g.val(g.at(2,head['비율'])))
            or not valid(g.val(v)) or g.val(v)!=g.val(total)):continue
        amounts.append((t,v,g.val(g.at(2,head['품목']))))
    matches=[(s,l,p,t,v) for s,l,p,name in names for t,v,item in amounts if item in (name,name+'외',name+'등')]
    if len(matches)!=1:return None
    s,l,p,t,v=matches[0]
    amount=number(t.cells[v])*SCALES[t.unit]
    if amount<=0 or amount!=int(amount):return None
    cell=dict(table=t.id,label_table=s.id,label=l,name=s.cells[l],share_cell=p,value=v,raw=t.cells[v],
              unit=t.unit,krw=int(amount),kind='매출',context=t.meta[v].get('ACONTEXT',''))
    return dict(extracted=[cell],layout='단일사업 공시 교차 확인',basis='공시매출',period='누적',scope='연결',
                table_id=t.id,fallback=f'{s.id} 사업부문 매출비중 100%와 {t.id} 당기 연결 품목 매출 100% 확인')

def extract_choice(f,tid,ids):
    if tid=='NONE':raise ValueError('표 미선택')
    try:return extract(f.tables[tid])
    except ValueError as exc:
        if str(exc)=='사업부 대신 지역 또는 고객 기준 표 선택':
            alt=single_segment(f,ids)
            if alt:return alt
        raise

