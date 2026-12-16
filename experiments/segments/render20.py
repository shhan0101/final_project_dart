import json,csv,re,base64
from pathlib import Path
from theme20_reason import explain
from zipfile import ZipFile,ZIP_DEFLATED
p=Path('results/theme_random20')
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
page=Path('compare20.html').read_text(encoding='utf-8-sig').replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</',r'<\/'))
for token,file in [('__CSV__','business_compare.csv'),('__THEMEFILE__','theme_matches.csv')]:
    page=page.replace(token,base64.b64encode((p/file).read_bytes()).decode())
(p/'report.html').write_text(page,encoding='utf8')
with ZipFile(p/'business_compare.zip','w',ZIP_DEFLATED) as z:
    for k in ['report.html','business_compare.csv','theme_matches.csv','business_compare.json']:z.write(p/k,k)
print(len(output),len(data))
