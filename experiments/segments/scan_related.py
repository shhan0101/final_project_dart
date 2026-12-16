from scan_subs import *
def both(c):
    raw=(src/idx[c]['경로']).read_bytes()
    found=set()
    for sec in (3,5):
        a=raw.find(f'AASSOCNOTE="D-0-3-{sec}-0"'.encode())
        if a<0:continue
        z=raw.find(f'AASSOCNOTE="D-0-3-{sec+1}-0"'.encode(),a)
        s=raw[a:z].decode('utf8','replace')
        for m in re.finditer(r'<TABLE .*?</TABLE>',s,re.S):
            if not re.search('종속기업|종속회사|지배기업|지배회사|모회사|모기업',m[0]):continue
            ctx=re.sub(r'\s','',s[max(0,m.start()-1550):m.start()]+m[0][:2200])
            if not ('특수관계' in ctx or '특수관계' in m[0] or 'RelatedPart' in m[0]):continue
            if re.search('보증|담보|소송|주식선택권|주식기준보상|약정한도|대출기관|보증기관|차입처',m[0][:2600]):continue
            if not ('특수관계' in m[0] or 'RelatedPart' in m[0] or re.search('매출|매입|회사명|기업명|거래처|법인명|관계기업|채권|채무',m[0][:2600])):continue
            if 'PFY2025' in m[0] and 'CFY2026' not in m[0]:continue
            span=0
            for row in re.findall(r'<TR\b.*?</TR>',m[0],re.S):
                if span<=0 and not re.search('종속기업|종속회사|지배기업|지배회사|모회사|모기업',row):continue
                cells=re.findall(r'<T[DHE]\b([^>]*)>(.*?)</T[DHE]>',row,re.S)
                for j,(attr,x) in enumerate(cells[:3]):
                    if re.fullmatch(r'(?:직접지배기업|지배기업|지배회사|모기업|모회사|종속기업|종속회사|연결대상종속기업|종속기업투자주식)(?:\(주?\*?\d+\))?',re.sub(r'\s','',x)):
                        size=re.search(r'ROWSPAN="(\d+)"',attr)
                        span=int(size[1]) if size else 1
                        kind=x;cells=cells[j+1:];break
                if span>0:
                    span-=1
                    if not cells:continue
                    x=html.unescape(cells[0][1]).strip()
                    if len(x)>70:continue
                    d=lookup(x)
                    if d and d!=c and ('종속' not in kind or sec==5):found.add((sec,kind,x,d))
    return c,sorted(found)
if __name__=='__main__':
    with cf.ThreadPoolExecutor(5) as pool:
        (out/'paired.json').write_text(json.dumps(dict(pool.map(both,idx)),ensure_ascii=False),encoding='utf8')
