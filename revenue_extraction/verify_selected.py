"""XML-only checks. No reference data and no table reselection."""
import re
from report_period import ACTIVE as PERIOD_SPEC
from revenue_period import period_matches
from table_search50 import number,flat,SCALES
from extract_selected import Grid,valid

def pos(k):
    return tuple(map(int,re.fullmatch(r'R(\d+)C(\d+)',k).groups()))
def value(s):
    s=re.sub(r'(?<=\d)\s*(?:\([$￥¥][\d,]+\)\s*)+$','',s)
    return number(re.sub(r'\s*\(\s*[\d.]+%\s*\)$','',s))
def scale(t):
    if t.unit:return t.unit
    m=re.search(r'단위[:：]([^)]{1,45})\)',flat(t.pre))
    units=re.findall('백만원|천원|억원|원',m[1]) if m else []
    if len(units)==1 and '금액' in t.text:return units[0]
    raise ValueError('금액 단위 없음')
def won(t,k,unit):
    x=value(t.cells[k])*SCALES[unit]
    if x!=int(x):raise ValueError('원 미만')
    return int(x)

def verify(t,cells):
    try:return inspect(t,cells)
    except (ArithmeticError,ValueError,KeyError,IndexError,AttributeError) as e:
        return dict(state='검산 보류',reason=str(e),cells=[],changes=[],flags=['원표 확인 필요'])

def checked_output(t,cells):
    audit=verify(t,cells)
    passed=audit['state']=='표내 일치' and not audit['flags']
    return dict(verification=audit,verified_cells=audit['cells'] if passed else [],
                next_state='검산 통과' if passed else '직접 검토')

def inspect(t,cells):
    if not cells:raise ValueError('추출 없음')
    g=Grid(t);unit=scale(t)
    changes=[];flags=[]
    def flag(msg):
        if msg not in flags:flags.append(msg)
    def change(msg):
        if msg not in changes:changes.append(msg)
    def row(y,x):return ''.join(g.val(k) for k in g.left(y,x))
    def head(y,x):return ''.join(g.val(k) for k in g.head(y,x))
    items=[]
    for cell in cells:
        l,v=cell['label'],cell['value']
        if cell.get('table',t.id)!=t.id or t.cells[l]!=cell['name'] or t.cells[v]!=cell['raw'] or won(t,v,unit)!=cell['krw']:
            raise ValueError('원문 명칭·금액·단위 불일치')
        items.append((l,v))
    if len(set(v for _,v in items))!=len(items):raise ValueError('금액 셀 중복')
    coords=[pos(v) for l,v in items]
    ys={y for y,x in coords};xs={x for y,x in coords}
    if len(ys)>1 and len(xs)>1:raise ValueError('복수 축에 걸친 금액')
    horizontal=len(ys)==1 and (len(xs)>1 or g.val(g.at(next(iter(ys)),1)) in ('수익','매출액','영업수익'))
    if horizontal:
        y=next(iter(ys))
        if g.val(g.at(y,1))=='총매출액':
            net=[i for i in g.rows if g.val(g.at(i,1)) in ('외부매출액','순매출액','외부고객으로부터의매출액')]
            if len(net)==1:
                y=net[0];items=[(l,g.at(y,x)) for (l,v),(_,x) in zip(items,coords)]
                change('총매출 → 외부매출')
            else:flag('총매출 기준 확인')
        if any('누적' in head(y,x) for x in xs) and any('3개월' in head(y,x) for x in xs):
            items=[(l,v) for l,v in items if '누적' in head(y,pos(v)[1])]
            change('3개월 중복 제거')
        for x in g.cols:
            k=g.at(y,x)
            if g.val(g.at(1,x))!='보고부문' or not valid(g.val(k)) or not g.current(k) or k in {v for _,v in items}:continue
            desc=[g.at(i,x) for i in range(2,y) if re.match(r'^[가-힣A-Za-z0-9]{1,20}사업부(문)?[는은]',g.val(g.at(i,x)))]
            if len(desc)==1 and g.val(g.at(1,x+1))=='기타부문':
                items.insert(0,(desc[0],k));change('설명에 명시된 보고부문 복원')
    else:
        x=next(iter(xs));y=min(ys)
        if re.search(PERIOD_SPEC.past+'(년|연도)',head(y,x)):
            now=[j for j in g.cols if re.search(PERIOD_SPEC.end[:4]+'(년|연도)',head(y,j)) and '금액' in head(y,j) and re.search(PERIOD_SPEC.header, head(y,j))]
            if len(now)==1:
                x=now[0];items=[(l,g.at(i,x)) for (l,v),(i,j) in zip(items,coords)]
                change(PERIOD_SPEC.label+' 당기 금액 열로 이동')
            else:flag('과거 기간 열')
        net=[j for j in g.cols if '연결제거후순매출액' in head(y,j)]
        if len(net)==1 and x!=net[0]:
            x=net[0];items=[(l,g.at(i,x)) for (l,v),(i,j) in zip(items,coords)]
            change('연결제거 후 순매출 사용')
        if g.val(g.at(1,1))=='영업부문' and all(g.val(l) in ('국내','해외') or '제거' in g.val(l) for l,v in items):
            items=[(g.at(pos(v)[0],1) if g.val(l) in ('국내','해외') else l,v) for l,v in items]
            change('지역 대신 상위 영업부문 사용')
    if not items or len({v for l,v in items})!=len(items):raise ValueError('금액 셀 누락 또는 중복')
    checked=[]
    for l,v in items:
        i,j=pos(v);label=t.cells[l]
        if not period_matches(t,g,v,PERIOD_SPEC):flag('누적 기간 재확인')
        if not horizontal and re.search('평균잔액|비중$|비율$|수량$|이자율$',head(i,j)):flag('매출액 열 아님')
        if re.match(r'^.{1,20}사업부(문)?[는은]',label):
            label=re.split('사업부문?[는은]',label)[0]+'사업부'
        if flat(label) in ('제품','상품','전사','제조','용역','국내','해외','보고부문','수출','내수','제품매출','기타매출','제품,상품'):flag('명칭 구체성 확인')
        if flat(label) in ('영업손익','영업이익','영업외손익','법인세비용','부문별이익합계'):flag('손익 항목 혼입')
        checked.append(dict(name=label,label=l,value=v,raw=t.cells[v],krw=won(t,v,unit)))
    if '별도매출액기준' in flat(t.post):flag('별도 기준')
    if len(set(k['name'] for k in checked))==1 and len(checked)>1:flag('단일 명칭 반복')
    if '수수료수익' in flat(t.pre[-45:]):flag('수수료 수익 범위')
    amount=sum(r['krw'] for r in checked)
    refs=[];formula=''
    def add(k):
        if not k or k in refs:return
        try:won(t,k,unit)
        except (ValueError,ArithmeticError):return
        refs.append(k)
    if horizontal:
        for j in g.cols:
            k=g.at(y,j)
            title=head(y,j)
            if not k or not period_matches(t,g,k,PERIOD_SPEC):continue
            if re.search(r'(합계|연결후금액)(?:누적)?$',title):add(k)
        if len(refs)>1:
            grand=[k for k in refs if re.search(r'합계합계|지역합계|기업전체합계|연결후금액|총계합계',head(y,pos(k)[1]))]
            if not grand and len(refs)==2 and any('조정' in head(y,pos(k)[1]) for k in refs):
                if not any(k in {v for l,v in items} for k in refs):
                    formula=' + '.join(refs)
            refs=grand
    else:
        for i in g.rows:
            if re.fullmatch(r'(?:총매출액|매출총계|매출합계|총합계|총계|연결합계|합계|부문합계|부문의합계합계|계)(?:\(.*\))?(?:내수|수출|합계|소계|계)?',row(i,x).lstrip('-')):
                add(g.at(i,x))
        if len(refs)>1:
            refs=[k for k in refs if not row(pos(k)[0],x).endswith(('수출','내수'))]
            after=[k for k in refs if '제거후' in row(pos(k)[0],x)]
            if after:refs=after
    total=None;ref=''
    if formula:total=sum(won(t,k,unit) for k in formula.split(' + '))
    if len(refs)==1:
        ref=refs[0]
        if ref in {v for l,v in items}:raise ValueError('추출에 검산 합계 포함')
        total=won(t,ref,unit)
    elif not horizontal and len(items)==1 and '연결제거후순매출액' in head(y,x):
        gross=[j for j in g.cols if head(y,j)=='매출액'];elim=[j for j in g.cols if head(y,j)=='연결제거']
        if len(gross)==len(elim)==1:
            p,q=g.at(y,gross[0]),g.at(y,elim[0])
            total=won(t,p,unit)-abs(won(t,q,unit));formula=f'{p} − |{q}|'
    tol=(len(items)+(2 if formula else 1))*SCALES[unit]/2
    diff=amount-total if total!=None else None
    state='합계 미확인' if diff==None else '표내 일치' if abs(diff)<=tol else '표내 불일치'
    return dict(state=state,cells=checked,unit=unit,amount=amount,ref=ref or formula,total=total,diff=diff,tolerance=tol,
                flags=flags,changes=changes,reason=' · '.join(flags))

