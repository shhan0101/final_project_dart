"""Extract auditable keywords, without child results, revenue targets or answer sheets."""
from sales_paths import grid,flat,IGNORE,ADJ,CHANNEL,role
from code765 import root,read,save
from collections import defaultdict,Counter
import re,sys,csv,unicodedata

def norm(s):return flat(unicodedata.normalize('NFKC',s)).casefold()
def key(s):
    s=re.sub(r'\((?:주|\*)\d*\)|\[\d+\]','',norm(s))
    s=re.sub(r'사업부문$|사업본부$|부문$|사업부$|본부$','',s)
    return re.sub('및|[&·ㆍ]','',s)
def kind(s):
    n=flat(s)
    if re.fullmatch('(?:주요)?(?:상표|브랜드)(?:명|등|명등)?',n):return '상표'
    if re.fullmatch('(?:구체적|주요)?용도(?:등)?',n):return '용도'
    if role(n)=='품목' or re.fullmatch('(?:주요)?(?:생산및판매제품|제품|품목|제품명|매출품목|제품및서비스|제품및용역|제품및상품|제품군|제품등|제품종류|생산품목|제품과서비스|재화및용역|재화와용역|상품명)(?:등|명|현황)?',n):return '품목'
    if re.fullmatch('(?:주요)?(?:사업내용|사업의내용|사업내역|영업내용|제품설명|사업|영업활동)',n) and n!='사업':return '사업설명'
    return ''
def generic(s):
    return bool(re.fullmatch(r'기타(?:사업|매출|영업|부)?|공통|기타등|그외|전체|전사|기타및공통',key(s)))
stop=re.compile(r'기타.*|해당없음|제품등?|상품|완제품|제품상품|상품제품|제상품|제.?품및상품|상품및제품|용역|서비스|서비스업|공통|전사|해외|국내|제조|판매|판매업|제조업|유통|수수료|임대|매출액?|기타매출|브랜드|주요제품|가공|사업|부문|품목|구분|생산|당사|[^가-힣a-zA-Z]*')
def tokens(text):
    text=re.sub(r'\((?:주|\*)\d*\)|\[주\d*\]','',text)
    text=re.sub(r'(?<=[가-힣])(?=[a-z]{2,}[A-Z])',',',text)
    for x in re.split(r'[,，、;ㆍ·•|∙]|(?:\s+(?:및|또는)\s+)|(?<![A-Za-z])/(?![A-Za-z])',text):
        x=re.sub(r'(\s*등(?:등)?|\s+외(?:\s*\d+종)?)$', '',x.strip(' \t-.※:~')).strip(' .-')
        n=flat(x)
        if not 2<=len(n)<=19 or re.search(r'합계|소계|원재료|^및|으로$|하는$|하고$|에서$|등의|그리고|관련된|통하여|위하여|영위|있으며|^등|^외$|^매출액|당분기|부문계',n) or re.search(r'[()%₩]|[0-9]원|합니다|입니다|있습니다|(?:하며|으로서|으로는|한다)$|매입처|특수관계|내부거래|주식회사|㈜',n):continue
        if stop.fullmatch(n) or IGNORE.fullmatch(n) or ADJ.match(n) or CHANNEL.fullmatch(n) or kind(n):continue
        yield x
def extract(rs,tabs):
    rows=[];by=defaultdict(set)
    for j,r in enumerate(rs):
        n=r['parent'];k=key(n.split(' / ')[-1])
        rows.append(dict(parent=n,terms=[],misc=generic(n),references=sorted({x.split(':')[0]for x in r['refs']})))
        if not generic(n) and k:by[k].add(j)
    for tid,b in tabs.items():
        label=flat(b['section'])
        if re.search('^(?:[0-9]+[.])?별도|^5[.]재무제표주석|원재료|생산설비|연구개발|목차|가격변동|주요계약|위험관리|주주|타법인|계열회사|종속기업|특수관계|재고자산',label):continue
        hdr=flat(''.join(list(b['cells'].values())[:12]))
        if re.search('매입액|매입유형|주요매입|구매액|거래처|가동률|생산능력|생산실적|생산지|생산량|단가|연구과제|투자목적|원재료명|수주잔고|주요고객',hdr):continue
        if not re.search('매출|비중|주요제품|주요사업|사업내용|영업활동|주요생산및판매',hdr):continue
        g=grid(b)
        heads={}
        for a,v in b['cells'].items():
            y,x=map(int,re.findall(r'\d+',a))
            if y<=5 and kind(v):heads[x]=(y,kind(v),a)
        if not heads:continue
        for i in range(2,g.h+1):
            for x,(y,field,h) in heads.items():
                if i<=y:continue
                cell=g.at(i,x)
                if not cell or cell==h or kind(g.val(cell)):continue
                for col in range(1,x):
                    ref=g.at(i,col)
                    if not ref or col in heads:continue
                    if not any(re.fullmatch(r'.*(?:부문|사업부|사업군|부문별|사업별|약칭|사업구분|구분|사업분야|사업부명|부문명|사업단위|부별|사업종류|사업본부|사업영역|사업종목|사업군구분|사업부별)',g.val(g.at(j,col)))for j in range(1,min(i,6))):continue
                    ids=by.get(key(g.val(ref)),())
                    if len(ids)!=1:continue
                    j=next(iter(ids));r=rows[j]
                    raw=b['cells'][cell]
                    for term in tokens(raw):
                        if key(term)==key(r['parent'].split(' / ')[-1]):continue
                        r['terms'].append(dict(word=term,field=field,table=tid,cell=cell,section=b['section'],parentCell=ref,source=raw))
                    break
    for r in rows:
        seen=set();result=[]
        for item in sorted(r['terms'],key=lambda x:(x['table']not in r['references'],['품목','용도','상표','사업설명'].index(x['field']))):
            n=norm(item['word'])
            if n not in seen:result.append(item);seen.add(n)
        r['terms']=result
    return rows
def dump(p,headers,rows):
    with p.open('w',encoding='utf-8-sig',newline='')as fp:
        writer=csv.writer(fp);writer.writerow(headers.split());writer.writerows(rows)
def main(w):
    d=w/'keywords';ps=read(w/'anchor/parents.json');u=read(w/'universe.json')
    allrows={};report=[];detail=[]
    for c,rs in ps.items():
        src=read(d/'cache'/(c+'.json'))
        assert src['receipt']==u[c]['q3']
        rows=extract(rs,src['tabs']);allrows[c]=rows
        for r in rows:
            base=[c,u[c]['name'],r['parent'],src['receipt']]
            state='기타 제외' if r['misc']else '확보' if r['terms'] else '미확보'
            report.append(base+[state,len(r['terms']),' | '.join(z['word'] for z in r['terms'])])
            for z in r['terms']:
                detail.append(base+[z[k]for k in ['word','field','section','table','parentCell','cell','source']])
    save(d/'terms.json',allrows)
    dump(d/'summary.csv','코드 기업 사업부 공시번호 상태 개수 키워드',report)
    dump(d/'evidence.csv','코드 기업 사업부 공시번호 키워드 종류 목차 표 사업부셀 키워드셀 원문',detail)
    print(Counter(x[4]for x in report),len(detail))
if __name__=='__main__':main(root/sys.argv[1])
