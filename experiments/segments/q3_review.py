"""Source-only supplemental schedules. Keep sales types separate from reporting segments."""
import re
from table_search50 import clean,flat,Table,SCALES,number

def event_hint(raw):
    # Screen each occurrence separately. A nearby accounting note must not mask a real sale.
    # Current-period statement cells provide stronger evidence than generic prose.
    for hit in re.finditer('중단(?:영업|사업)',raw):
        start=raw.rfind('<TR',max(0,hit.start()-850),hit.start())
        end=raw.find('</TR>',hit.end(),hit.end()+5500)
        if start<0 or end<0 or '</TR>' in raw[start:hit.start()] or '<TR' in raw[hit.end():end]:continue
        row=raw[start:end+5]
        if not re.match(r'^중단(?:영업|사업)(?:이익|손익|손실|수익|매출)',flat(clean(row))):continue
        for attrs,v in re.findall(r'<TE\b([^>]*)>(.*?)</TE>',row,re.S):
            if 'CFY2026dTQA_' in attrs and re.search('[1-9]',clean(v)) and re.fullmatch(r'[-()0-9,]+',clean(v)):
                return '당기 누적 금액 확인 · '+clean(row)[:150]
    for m in re.finditer('중단(?:영업|사업)',raw):
        left=clean(raw[max(0,m.start()-450):m.start()])[-100:]
        right=clean(raw[m.end():m.end()+500])[:115]
        s=left+' '+m[0]+right
        if re.search('표시되지|분류되지|해당하지|아니므로|분류하지|인식하지|중단영업이없|전기중|전분기중|전기에|전분기에|전분기말|지난해',flat(left[-95:]+m[0]+right[:42])):continue
        if not re.search(r'당분기|당기중|금분기|2026년|2026[.]|당기누적',flat(s)):continue
        if re.search(r'전분기|제\d+기및제\d+기|전기에|전기중|비교표시',flat(s)):continue
        local=flat(left[-40:]+m[0]+right[:45])
        if re.search(r'1118호|범주|기준서|회계정책|분류되지않|분류하도록|분류해야|적용시|분류하는경우|해당사항없|공시예시',local):continue
        if re.search(r'중단(?:영업|사업)(?:손익)?으로(?:재)?분류(?:하였|되었|했|되어|하였|하였습|하고있)|중단(?:영업|사업)(?:으로)?(?:제외|을제외|으로표시하였)|중단(?:영업|사업)매출(?:액)?\(?[1-9]',local):
            return s
        if re.search('지배력.{0,6}상실|매각하였|양도하였|처분하였|매각됨|영업중단|청산하였',flat(s)) and not re.search('1118호|범주|회계정책|기준서',flat(s)):
            return s
    return ''

def fallback(raw,st):
    target=st.get('TQA')
    if not target:return
    if st['scope']=='연결':raw=raw.partition('AASSOCNOTE="D-0-3-4-0"')[0]
    singles=[];checks=[]
    for idx,m in enumerate(re.finditer(r'<TABLE .*?</TABLE>',raw,re.S),1):
        tab=m[0]
        if not re.search('매출|수익|지분법|부문|품목|품 목',tab):continue
        text=flat(clean(tab))
        if len(text)>30000:continue
        pre=clean(raw[max(0,m.start()-1800):m.start()])[-240:]
        if re.search('전분기$|전기말$|별도기준|개별기준',flat(pre)[-45:]):continue
        t=Table(idx,tab,'',pre,'');_=t.grid
        cells=t.cells; unit=SCALES.get(t.unit)
        def key(i,j):return f'R{i}C{j}'
        def val(i,j):return flat(cells.get(key(i,j),''))
        def num(i,j):
            v=val(i,j)
            if v in ('-','–'):return 0
            v=re.sub(r'(?<=\d)\([\d.]+%?\)$','',v)
            if not re.fullmatch(r'\(?-?[0-9,]+\)?',v):raise ValueError
            return int(number(v)*unit)
        def pack(kind,parts,notes=''):
            if not parts:return
            gap=sum(x[1] for x in parts)-target
            if abs(gap)*1000>target or abs(gap)*2>unit*sum(len(x[2].split()) for x in parts):return
            checks.append(dict(table=t.id,kind=kind,parts=parts,delta=gap,notes=notes,unit=unit))
        h=len(t.grid)
        try:
            if not unit:
                if '부문별수익내역' not in flat(pre) or val(1,1)!='당분기':continue
                unit=1 # infer only with an exact independent KRW total
            if val(1,1)=='당분기' and val(2,1)=='매출액' and '부문별수익내역' in flat(pre):
                end=next(j for j in range(3,90) if val(1,j)=='합계')
                if num(2,end)==target and not re.search('한국|중국|미국|국내|해외|지역',text[:60]):
                    pack('보고부문',[(val(1,j),num(2,j),key(2,j))for j in range(2,end) if val(2,j)!='-'],'당분기 합계 원 단위 일치')
            if re.fullmatch('[IⅠ][.]영업수익',val(3,1)) and val(2,3)=='누적' and num(3,3)==target:
                parts=[]
                for i in range(4,h+1):
                    if re.match('[IⅡⅠ]',val(i,1)):break
                    if re.match(r'\d+[.]',val(i,1)):parts.append((val(i,1),num(i,3),key(i,3)))
                if len(parts)>1:pack('영업수익 유형',parts,'상위 번호만 사용, 괄호 하위 계정 제외')
            if val(2,3)==val(2,5)=='누적' and val(1,2)=='한시점에인식' and val(1,4)=='기간에걸쳐인식' and val(h,1)=='합계':
                if all(val(i,1).endswith('매출') for i in range(3,h)):
                    pack('매출유형',[(val(i,1),num(i,3)+num(i,5),key(i,3)+' '+key(i,5))for i in range(3,h)],'인식시점별 누적 열 합산')
            if val(3,4)=='누적' and val(4,1).startswith('고객과의계약') and num(4,4)==target and val(h,2)=='매출차감액':
                pack('매출유형 및 차감',[(val(i,2),num(i,4),key(i,4)) for i in range(5,h+1)])
            if val(6,1)=='매출및지분법손익' and val(5,3)==val(5,6)=='중요한조정사항' and 2*abs(num(6,8)-target)<=unit:
                if all(abs(num(6,j)+num(6,j+1)-num(6,j+2))<=unit for j in [2,5]):
                    pack('조정 후 부문 수익',[(val(3,2),num(6,4),key(6,4)),(val(2,5),num(6,7),key(6,7))],'지분법 포함, 조정액을 내부매출로 분류하지 않음')
            if val(3,1).startswith('외부고객으로부터의수익') and val(2,8)=='합계' and val(5,1)=='지분법손익':
                if abs(num(3,8)+num(5,8)-target)<=unit:
                    pack('외부수익 및 지분법',[(val(2,j),num(3,j),key(3,j))for j in range(2,8)]+[('지분법손익',num(5,8),key(5,8))],'지분법은 외부매출과 별도')
            start=2 if val(1,1).startswith('(단위') else 1
            if val(start,1)=='사업부문' and '3분기' in text[:64] and val(h,1) in ('합계','매출합계'):
                for j in [3,4]:
                    if val(start+1,j)=='매출액' or '3분기' in val(start,j):
                        i=start+2 if val(start+1,j)=='매출액' else start+1
                        if h==i+1 and val(i,1) not in ('','전체','전사','기타','합계') and num(h,j)==num(i,j) and 2*abs(num(i,j)-target)<=unit:
                            singles.append((val(i,1),num(i,j),t.id,key(i,j),unit))
            if val(start,1)=='품목군' and val(start,4)=='매출액' and val(start+1,5)=='100%' and val(h,1)=='계' and num(h,4)==num(start+1,4):
                pack('단일 품목군',[(val(start+1,1),num(h,4),key(start+1,4))])
            if val(start,1)=='사업부문' and val(start,2)=='매출유형' and val(start,3)=='품목' and val(start,6).startswith('매출액'):
                if not any(val(h,j) in ('계','합계') for j in (1,2,3)) or 2*abs(num(h,6)-target)>unit:continue
                parts=[];sub='';typ=''
                for i in range(start+1,h):
                    if val(i,1)=='소계':continue
                    if val(i,1)=='매출장려금':
                        if num(i-1,6)-num(i,6)!=num(h,6):raise ValueError
                        parts.append(('매출장려금',-num(i,6),key(i,6)));continue
                    sub=val(i,1) or sub;typ=val(i,2) or typ
                    parts.append((' / '.join([sub,typ,val(i,3)]),num(i,6),key(i,6)))
                pack('품목·매출유형',parts)
        except (StopIteration,ValueError,ArithmeticError,KeyError):continue
    for label,amount,tid,k,unit in singles:
        if any(n==label and v==amount and other!=tid for n,v,other,_,_ in singles):
            return dict(table=tid,kind='단일 사업부',parts=[(label,amount,k)],delta=amount-target,notes='동일 항목 교차확인 '+','.join(x[2] for x in singles if x[:2]==(label,amount)),unit=unit)
    if checks:return checks[0]

