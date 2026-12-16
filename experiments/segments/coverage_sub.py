from scan_parent import *
from collections import Counter
rows=[r for r in csv.DictReader((src/'xml_index.csv').open(encoding='utf-8-sig')) if r['구분']=='본문']
def check(r):
    with open(src/r['경로'],'rb') as f:
        f.seek(max(0,int(r['바이트'])-320000))
        s=f.read().decode('utf8','ignore')
        if '연결대상 종속회사 현황(상세)</TITLE>' not in s:
            f.seek(0);s=f.read().decode('utf8','ignore')
    m=re.search(r'<TITLE\b[^>]*>[^<]*연결대상\s*종속회사\s*현황\s*\(상세\)\s*</TITLE>',s)
    if not m:return '제목 미탐지'
    t=s[m.end():].split('<TITLE')[0]
    if re.search('기재하지|기재를 생략|기재 생략|기재하지|생략하|생략합',t[:490]) and 'CRP_NM' not in t:return '생략'
    for b in re.findall(r'<TABLE .*?</TABLE>',t,re.S):
        if '상호' not in b and '회사명' not in b:continue
        for v in re.findall(r'<TR\b.*?</TR>',b,re.S):
            cells=[''.join(re.sub('<[^>]*>','',x).split()) for x in re.findall(r'<T[DE]\b[^>]*>(.*?)</T[DE]>',v,re.S)]
            if len(cells)>=4 and len(cells[0])>=2 and not cells[0].startswith(('해당','--','없음')) and sum(x not in ('','-','–') for x in cells)>=3:return '명단행 탐지'
    return '기타'
if __name__=='__main__':
    with cf.ThreadPoolExecutor(6) as pool: result=list(pool.map(check,rows))
    a={};b={}
    for r,x in zip(rows,result):
        a.setdefault(r['종류'],Counter())[x]+=1;b[r['종목코드'],r['결산기']]=x
    print(len(rows),a)
    ef=set(json.load(open('results/etf_q3_gate/universe.json',encoding='utf8')))&idx.keys()
    for codes in [idx,ef]:
        print(len(codes),[sum(any(b.get((c,d))=='명단행 탐지' for d in dates) for c in codes) for dates in [['2026.09'],['2026.06'],['2026.06','2025.12'],['2026.09','2026.06','2025.12']]])
    with (out/'subsidiary_coverage.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['코드','기업','보고서','결산기','접수번호','상세표 검사']);w.writerows([[r[k] for k in ['종목코드','회사','종류','결산기','접수번호']]+[x] for r,x in zip(rows,result)])

