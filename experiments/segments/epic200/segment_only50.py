"""2026Q3 parent revenue -> one Segment Agent -> local checks. Offline by default."""
import argparse,csv,re
from collections import Counter
import split50 as agent
from split50 import Filing,sample,evidence,path,c
from loop_docs import RUN as INDEX
from verified_tables import number,compact

DEST=INDEX.parent/'segment_only50'
def classify(title,headers,names):
    title=c.compact(title)
    headers=c.compact(headers)
    if re.search(r'(품목|제품|상품|서비스)별(매출|구분|수익|내역|정보)',title):
        return 'product'
    if '제품과용역' in headers and '보고부문' not in headers and '영업부문' not in headers:
        return 'product'
    if re.search('보고부문|영업부문|사업부문',title+headers) or all(re.search('부문|사업부',x) for x in names):
        return 'segment'
    return 'unknown'
def check_total(f):
    n,k=f.d['source'];t=f.table(n)
    ctx=t.attrs[k]['ACONTEXT']
    if not (ctx.startswith('CFY2026dTQA_') and ctx.endswith('_SeparateMember') and
            t.attrs[k]['ACODE']=='ifrs-full_Revenue' and number(t,k)==f.target and f.target>0):
        raise ValueError('별도 누적 매출 근거 불일치')
def aligned(t,label,k):
    ids={p for p in t.cells if compact(t,p)==c.compact(label)}
    return any(k in row and (ids.intersection(row) or any(j<len(r) and r[j] in ids for r in t.grid[:i]))
        for i,row in enumerate(t.grid) for j,v in enumerate(row) if v==k)
def validate(f,a):
    if f.singles:return '단일부문',[],f.singles[0]
    if a.get('kind')=='review':return '근거 미확정',[],a['reason']
    try:rows=f.validate(a)
    except (ValueError,KeyError,TypeError) as exc:
        return ('합계 불일치' if '검산 실패 차이' in str(exc) else '근거 미확정'),[],str(exc)
    main=[z for z in rows if not z['adj']]
    ids={int(k[1:].split(':')[0]) for z in main for k in z['cells']}
    if len(ids)!=1:return '근거 미확정',[],'사업부 기준표 혼합'
    n=next(iter(ids));t=f.table(n)
    header=' '.join(t.cells.get(k,'') for r in t.grid[:5] for k in r)
    axis=classify(t.preceding[-105:],header,[z['name'] for z in main])
    if axis=='product':return '제품표 제외',[],f'T{n} {t.preceding[-75:]}'
    if axis!='segment':return '근거 미확정',[],f'T{n} 사업부 구분 근거 부족'
    for z in main:
        if not all(aligned(t,z['name'],k.split(':')[1]) for k in z['cells']):
            return '근거 미확정',[],f"T{n} {z['name']} 금액행·열 불일치"
    if f.idx[n-1][3]=='본문':
        return '본문 후보',rows,'본문 검산 통과, 공식 보고부문 여부 별도 확인'
    if a['kind']!='segment':return '근거 미확정',[],'법인 구분 검토'
    return '사업부 검산',rows,'별도주석 사업부 금액 검산'
def run(allow_api=False):
    DEST.mkdir(exist_ok=True)
    out=[];facts=[]
    for d in sample():
        code=d['code'];f=Filing(code);check_total(f)
        text=evidence(f);file=path(code,'segment')
        if not file.exists() and not allow_api:raise FileNotFoundError(file)
        # Reuse exact same input and schema fingerprints, no calls on cache hits.
        if not file.exists() and not hasattr(agent,'client'):
            agent.client=agent.OpenAI(api_key=agent.dotenv_values(agent.ROOT.parents[1]/'.env')['OPENAI_API_KEY'],timeout=120,max_retries=0)
        a=agent.invoke(code,'segment',text)
        kind,rows,reason=validate(f,a)
        delta=sum(z['krw'] for z in rows)-f.target if rows else None
        if kind=='합계 불일치':
            delta=int(re.search(r'차이 ([-\d,]+)원',reason)[1].replace(',',''))
        out.append([code,d['name'],d['receipt'],f.target,'T%s:%s'%tuple(f.d['source']),kind,delta,reason,a.get('reason','')])
        for z in rows:facts.append([code,d['name'],d['receipt'],kind,z['name'],z['krw'],','.join(z['cells']),int(z['adj'])])
    for name,header,data in [('coverage','code,company,receipt,total_krw,total_cell,status,delta_krw,check_reason,agent_reason',out),
                             ('segments','code,company,receipt,status,name,krw,cells,adjustment',facts)]:
        with (DEST/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as h:
            w=csv.writer(h);w.writerow(header.split(','));w.writerows(data)
    print(Counter(r[5] for r in out))
    for r in out:
        if r[5] not in ('근거 미확정','단일부문'):print(r[1],r[5],r[6])
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--allow-missing-api',action='store_true')
    run(parser.parse_args().allow_missing_api)
