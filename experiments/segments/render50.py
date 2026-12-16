import json,csv,re,base64
from pathlib import Path
from theme20_reason import explain
from zipfile import ZipFile,ZIP_DEFLATED
p=Path('results/theme_random50')
def load(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def key(s):return re.sub(r'\s','',s)
data=load(p/'business_compare.json')
records=list(csv.reader((p/'detail.csv').read_text(encoding='utf-8-sig').splitlines()))[1:]
output=[]
for d in data:
    c=d['c'];groups={};d['themes']=groups
    if c in ('001040','035420'):
        prev=load(p.parent/'theme_pair_q3'/('result'+c+'.json'))
        reason={key(n['name']):x.get('why') for n,x in zip(prev['parents'],prev['items'])}
    else:reason={}
    def put(parent,label,value,theme,method,ref,why):
        why=explain(c,ref.split(' · ')[-1],why)
        if c=='001040' and ref.startswith('T191 순매출'):
            ref='T191:R4C'+str(int(ref.split('#')[-1])+2)
        if c=='035420' and ref=='T123#1':ref='T123:R3C4'
        if method=='강제 기타':
            why={
              '000230':'미용 의료기기와 소프트웨어 개발 매출이 묶여 있어 두 사업의 금액을 구분하지 못했습니다.',
              '000020':'의약품 제조·판매와 임대가 합산돼 있습니다. 품목별 표에서 해당 사업부의 전체 매출과 일치하는 분해를 확인하지 못했습니다.',
              '317400':'홈네트워크, 옵션공사, 시설 운영 등이 함께 공시돼 테마별 누적 매출을 분리할 수 없습니다.',
              '003570':'운수장비 한 항목에 서로 다른 산업용 제품이 포함돼 사업별 금액을 나눌 수 없습니다.',
              '003010':'일반판매에 기계·엔진 판매와 임대 등이 포함돼 있고 같은 기준의 테마별 금액을 확인하지 못했습니다.',
              '001740':'화학과 철강 상품을 함께 거래하지만 트레이딩 순매출은 한 금액으로만 제시됐습니다.',
              '012630':'소재 부문 전체와 HDC현대EP의 세부 사업 표가 같은 범위인지 확인되지 않아 매출 배분을 보류했습니다.'
            }.get(c,why)
            if c=='034730':
                why='SK 연결 기준의 '+parent+' 매출을 테마별로 나눌 수 있는 동일 범위의 세부 금액이 확인되지 않았습니다.'
        if not why:raise ValueError((c,ref))
        groups.setdefault(parent,[]).append(dict(label=label,v=value,t=theme,m=method,ref=ref,why=why))
        output.append([d['name'],c,parent,label,value,theme,method,ref,why,d['url']])
    business={key(x[0]):x[0] for x,_,_ in d['pairs'] if x}
    if c in ('033250','002390'):
        for x,_,_ in d['pairs']:
            if not x:continue
            label,v,ref=x
            tag='기타' if label=='기타' else '자동차' if c=='033250' else '바이오/헬스케어'
            why='공시에 기타로 명시된 매출입니다.' if tag=='기타' else '자동차 차체·조향·현가 관련 부품입니다.' if tag=='자동차' else '의약품 또는 시약·의료기기 사업입니다.'
            put(label,label,v,tag,'공시 기반 보정',ref,why)
        continue
    for _,code,parent,label,v,j,t,m,ref,why,url in records:
        if code!=c:continue
        if business:parent=business[key(parent)]
        if m.startswith('혼합'):
            m='강제 기타'
            if c=='035420':why='중개수수료·멤버십·치지직 등이 묶여 있어 각각의 연결 매출을 분리하지 못했습니다.'
        if c=='001040':
            for prefix,company in [('T28:','대한통운'),('T32:','올리브영'),('T11:','CJ ENM')]:
                if ref.startswith(prefix):label=company+' · '+label
            if '#' in ref:ref='T191 순매출 '+ref
        if c=='035420' and ref.startswith('I'):ref='IR 3쪽 · '+ref
        put(parent,label,int(v),t,m,ref,why or reason.get(key(parent)) or '공시상 기타 매출입니다.')
    assert groups and all(a[0] in groups for a,b,k in d['pairs'] if a and a[1])
with (p/'theme_matches.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow('기업 코드 사업부 세부항목 분류금액원 테마 판정 근거 판단이유 공시'.split());w.writerows(output)
from collections import Counter
overview=[]
for i,d in enumerate(data):
    d['cohort']='기존' if i<20 else '신규'
    rr=[x for parts in d['themes'].values() for x in parts]
    d['forced']=sum(x['m']=='강제 기타' for x in rr)
    if d['c']=='329180':
        d['note']='한경 엔진 매출이 공시 엔진기계보다 8,339.41억원 큽니다. 공시에서만 차감한 내부매출 2,096.94억원까지 합치면 차이는 10,436.35억원입니다.'
    if d['c']=='088980':d['note']='공식 IR의 1~9월 비연결 수익을 참고로 표시합니다. DART 사업부 표와 한경 엑셀이 없어 합계 비교에서 제외했습니다.'
    overview.append([d['cohort'],d['name'],d['c'],d['flag'],d['a'],d['b'],d['rate'],len(rr),d['forced'],', '.join(dict.fromkeys(x['t'] for x in rr)),d['url']])
with (p/'summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow('표본 기업 코드 판정 공시합계원 한경합계원 절대오차율퍼센트 테마행수 강제기타행수 테마 원본'.split());w.writerows(overview)
for group in [overview[:20],overview[20:],overview]:
    print(Counter(x[3] for x in group),sum(x[7] for x in group),sum(x[8] for x in group),sum(x[8]>0 for x in group))
page=Path('compare50.html').read_text(encoding='utf-8-sig').replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</',r'<\/'))
for token,file in [('__CSV__','business_compare.csv'),('__THEMEFILE__','theme_matches.csv')]:
    page=page.replace(token,base64.b64encode((p/file).read_bytes()).decode())
(p/'report.html').write_text(page,encoding='utf8')
Path(p/'data.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
with ZipFile(p/'business_compare.zip','w',ZIP_DEFLATED) as z:
    for k in ['report.html','business_compare.csv','theme_matches.csv','business_compare.json','summary.csv','sample.json','cost.csv','data.json']:z.write(p/k,k)
print(len(output),len(data))
