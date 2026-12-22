"""DART side only. No reference data from external vendor."""
from tf50 import *
def geo(s):
    return bool(re.fullmatch(r'(국내|해외|한국|외국|내수|수출|국외|미주|유럽|아시아|북미|중국|일본|기타지역|대한민국)(지역|사업|부문|사업부문|매출|매출액)?',flat(s)))
def product_rows(ts,total):
    options=[]
    for k,t in ts.items():
        if not t.grid or t.unit!='백만원':continue
        head=flat(t.grid[0])
        if '사업부문' not in head:continue
        def cols(line):return {int(j):v.strip() for j,v in re.findall(r'R\d+C(\d+)=(.*?)(?= R\d+C\d+=|$)',line)}
        headers=cols(t.grid[0]);prod=next((j for j,v in headers.items() if flat(v)=='품목'),None)
        col=next((j for j,v in headers.items() if flat(v)=='매출액' or '3분기' in flat(v)),None)
        if not col:continue
        group=[];sumrow=None
        for y,line in enumerate(t.grid[1:],2):
            vals=cols(line);key=f'R{y}C{col}'
            if col not in vals:continue
            if re.fullmatch('합계|총계',flat(vals.get(1,''))):
                sumrow=amount(t,key);break
            label=vals.get(prod) if prod else vals.get(1)
            if label=='-':label=vals.get(2)
            if not label or geo(label):break
            if vals[col] in ['-','–']:continue
            try:v=amount(t,key)
            except Exception:break
            group.append([label,v,k+':'+key])
        if not group or sumrow!=sum(v for _,v,_ in group):continue
        if abs(sumrow-total)<=1000000:options.append((0,'품목' if prod else '사업부',group))
        elif not prod and '매출실적' in t.pre and any('3개월' in u.text[:100] and f'{sumrow//1000000:,},' in u.text[:190] and '매출액' in u.text[:160] for u in ts.values()):
            options.append((1,'별도',group))
    return min(options,key=lambda a:a[0])[1:] if options else ('없음',[])
def extract(c):
    a=read(W/'output'/(c+'.json'));rs=[r for r in rows if r[0]==c];tot=a['statement']['TQA']
    data=[];adj=[];kind=a['statement']['scope'];note=''
    if not rs:return '없음',[],[],'전사 영업수익만 확인돼 사업부 비교에서 제외했습니다.'
    if any(geo(r[6]) for r in rs):
        alt,items=product_rows(index(dict(code=c))['tables'],tot)
        return alt,items,[],{'별도':'연결 보고부문은 하나입니다. 사업별 금액은 별도재무제표 기준으로 비교합니다.','품목':'공시 주요 제품별 매출입니다.','없음':'사업별 금액을 확인하지 못했습니다.'}.get(alt,'')
    if any('고객과의 계약' in r[6] for r in rs):
        return '없음',[],[],'공시 수익 유형과 판매경로는 사업부가 아니므로 제외했습니다.'
    gross=all(r[10] and r[8] for r in rs) and any(int(r[10])!=int(r[8]) for r in rs)
    gross_refs={}
    if gross:
        tables=index(dict(code=c))['tables']
        for row in rs:
            key=row[4]
            for h in re.findall(r'R\d+C\d+',row[11]):
                try:
                    if amount(tables[key],h)==int(row[10]):
                        gross_refs[id(row)]=key+':'+h
                        break
                except (KeyError,ValueError,ArithmeticError,TypeError):continue
        # If the amount cannot be traced, retain the original selected basis.
        gross=len(gross_refs)==len(rs)
    for r in rs:
        label=r[6].replace(' &',' & ').replace('  ',' ').replace('기 타','기타').strip()
        v=int(r[10] if gross else r[7])
        ref=r[11] if r[11].startswith('T') else r[4]+':'+r[11]
        if gross:ref=gross_refs[id(r)]
        ls=adj if v<0 or re.search('조정|제거|상계',label) else data
        found=next((x for x in ls if x[0]==label),None)
        if found:found[1]+=v;found[2]+=' · '+ref
        else:ls.append([label,v,ref])
    if gross:
        adj.append(['내부매출 제거',sum(int(r[8])-int(r[10]) for r in rs),' · '.join(r[4]+' '+r[11] for r in rs if r[8]!=r[10])])
        note='조정 전 사업부 매출을 비교합니다. 내부매출 제거액은 아래에 따로 표시했습니다.'
    return kind,data,adj,note
