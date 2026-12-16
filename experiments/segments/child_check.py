"""Check one level against DART only. Keep original extraction unchanged."""
from code765 import read,root,save,sys
from sales_paths import grid,role,flat,CHANNEL,IGNORE,ADJ
from verify_selected import pos,won,SCALES
from collections import defaultdict,Counter
import re,csv
def norm(x):return flat(x).casefold()
def parentkey(n):return re.sub(r'(?<=.)사업부문$|(?<=.)부문$','',norm(n))
total=re.compile(r'^(?:단순합계|총계|소계|계|합계|부문합계|매출합계|부문계|총합계|매출총계|소계액)(?:\(.*\))?$')
reject=re.compile(r'^(?:매출|수익|보고부문|영업부문|매출액|총매출액|고객과의계약에서생기는수익|외부고객매출|내부고객매출|전사|구분|국내|해외|한국|미국|중국|일본|유럽|아시아|북미|기타지역|제품과용역|수출|내수|금액|부문|연결실체|연결후금액|판매|비중|비율)$|지역별|수익인식시점|한시점에|기간에걸쳐|외부고객으로|영업이익|매출원가|당기순이익|총자산|[가-힣]소계$|[가-힣]합계$')
def good(n):
    v=flat(n)
    return bool(v and not (total.fullmatch(v) or reject.search(v) or CHANNEL.fullmatch(v) or IGNORE.fullmatch(v) or role(v) or ADJ.match(v)))
def parents(a):
    groups=defaultdict(list)
    for r in a['rows']:
        dims=r['dimensions']
        if dims['조정'] or ADJ.match(flat(r['name'])):continue
        n=' / '.join(x['text'] for x in dims['사업부문'])
        if not n and a.get('scope') in ('사업부','단일 사업부'):n=r['name']
        if re.fullmatch(r'전체연결|전체|연결전체|(?:국내|해외|국외|한국내|중국내|미국내|미국|중국|일본|유럽|아시아|북미|인도)(?:사업)?(?:부문)?(?:\(.*\))?',flat(n)):continue
        if n and not total.match(flat(n)) and flat(n) not in ('보고부문','영업부문','전사','총매출액','합계','매출액','수익'):
            groups[norm(n)].append((n,r))
    return [(v[0][0],[r for n,r in v]) for v in groups.values() if sum(r['krw'] for n,r in v)>0]
def amount(g,k,u):
    try:return won(g.t,k,u)
    except (KeyError,ValueError,ArithmeticError):return None
def group(entries):
    d={}
    for name,t,k,v in entries:
        z=norm(name)
        if z not in d:d[z]=dict(name=name,amount=0,cells=[])
        d[z]['amount']+=v;d[z]['cells'].append(t+':'+k)
    return list(d.values())
def split(items,parent):
    return len([x for x in items if x['amount']>0])>=2 and all(good(x['name']) and norm(x['name'])!=norm(parent) and x['amount']>=0 for x in items)
def near(x,y,bound):
    return abs(x-y)<=bound and abs(x-y)*1000<=abs(y)
def check(a,grids,n,rs):
    q3="TQA" in a["statement"]
    target=sum(r['krw'] for r in rs);base=SCALES[a['unit']]
    refs={r['table']+':'+r['value'] for r in rs}
    assert len(refs)==len(rs)
    picks=[];controls=[];failed=[]
    def offer(entries,adj,unit,axis,section):
        if not entries:return
        items=group(entries)
        if not split(items,n):return
        ids={t+':'+k for _,t,k,_ in entries+adj}
        if len(ids)!=len(entries)+len(adj):return
        if ids&refs and ids!=refs:return
        if len({t for _,t,k,v in entries+adj})>1:return
        val=sum(x[-1] for x in entries+adj)
        bound=(len(ids)*unit+len(refs)*base)//2
        cand=dict(children=items,adjust=group(adj),sum=val,delta=val-target,axis=axis,section=section,unit=unit,limit=min(bound,target//1000),table=entries[0][1])
        if not near(val,target,bound):failed.append(cand);return
        picks.append((cand,ids))
    # Leaf rows already extracted. They are not independent evidence of a subtotal.
    for axis in ['매출유형','품목','세부구분']:
        entries=[]
        for r in rs:
            labels=r['dimensions'][axis]
            if len(labels)!=1:break
            entries.append((labels[0]['text'],r['table'],r['value'],r['krw']))
        else:
            if len({r['table'] for r in rs})==1:offer(entries,[],base,axis,grids[rs[0]['table']][0]['section'])
    for tid,(b,g,index) in grids.items():
        u=b['unit'];unit=SCALES[u];v=g.val
        same=any(r['table']==tid for r in rs)
        if not same:
            context=flat(b['pre']+b['section'])
            if re.search('가격변동|제품의가격|가격추이|단가추이|원재료|생산실적|생산능력|매입현황|수주잔고|투자계획|USD|원/톤|지배기업의주요제품',context):continue
            if not re.search('매출|영업수익|부문별재무정보',context+flat(''.join(list(b['cells'].values())[:16]))):continue
        if not same and parentkey(n) in ('기타','기타사업','기타매출','기타제품','공통'):continue
        for label in index.get(parentkey(n),[]):
            y,j=pos(label)
            if j>7 or y<2:continue
            heads=[v(g.at(h,j)) for h in range(1,min(y,5))]
            if not any(role(h)=='사업부문' or h in ('보고부문','사업구분','사업부문구분') for h in heads) and not (same and any(r['label']==label for r in rs)):continue
            ys=[i for i in g.rows if g.at(i,j)==label]
            for x in range(j+1,min(g.w,20)+1):
                header=''.join(dict.fromkeys(v(g.at(i,x)) for i in range(1,min(y,5))))
                if re.search('비중|비율|수량|가격|이익|원가|3개월|전반기|전기|202[0-5]|전년|자산|비용|부채|매입|생산|수주',header):continue
                fixed=same and any(pos(r['value'])[1]==x and r['table']==tid for r in rs)
                if q3 and re.search('반기|1분기|2분기|전분기|전3분기',header):continue
                if not fixed and not re.search('2026|당분기|3분기|누적' if q3 else '2026|당반기|반기|상반기|누적',header):continue
                if not fixed and re.search('제[0-9]+기',header) and not re.search('2026|당반기|당분기',header):
                    if any(('분기' if q3 else '반기') in v(g.at(1,k)) for k in range(1,x)):continue
                vals=[]
                for i in ys:
                    k=g.at(i,x)
                    if not k or pos(k)!=(i,x):continue
                    ctx=b['spans'][k].get('ACONTEXT','')
                    if ctx and not ctx.startswith('CFY2026dTQA' if q3 else 'CFY2026dHYA'):continue
                    val=amount(g,k,u)
                    if val==None:continue
                    path=g.path(g.at(i,z) for z in range(j+1,x))
                    vals.append((path,k,val))
                if not vals:continue
                for path,k,val in vals:
                    if (len(vals)==1 or any(total.fullmatch(v(l)) or v(l) in ('매출액','영업수익','순매출액') for l in path)) and near(val,target,(unit+len(refs)*base)//2):
                        controls.append((tid+':'+k,val,unit))
                if len(vals)<2:continue
                for axis in ('매출유형','품목'):
                    entries=[];adj=[]
                    for path,k,val in vals:
                        if any(total.fullmatch(v(l)) for l in path):continue
                        if val==0:continue
                        ad=next((l for l in path if ADJ.match(v(l))),None)
                        if ad:
                            if val>0:break
                            adj.append((g.t.cells[ad],tid,k,val));continue
                        child=next((l for l in path if any(role(v(g.at(i,pos(l)[1])))==axis for i in range(1,min(y,5)))),None)
                        if not child or not good(v(child)):break
                        entries.append((g.t.cells[child],tid,k,val))
                    else:offer(entries,adj,unit,axis,b['section'])
    result=dict(parent=n,amount=target,refs=sorted(refs),status='세부 금액 미확보')
    ranked=[]
    for cand,ids in picks:
        control=next(((k,val) for k,val,unit in controls if k not in ids and not (len(refs)>1 and k in refs) and near(cand['sum'],val,(cand['unit']*len(ids)+unit)//2)),None)
        if not control and not refs&ids and len(refs)==1:control=(next(iter(refs)),target)
        if control:
            cand.update(control=control[0],subtotal=control[1],difference=cand['sum']-control[1])
            state='동일 표 검산' if control[0].split(':')[0]==cand['table'] else '다른 표 검산'
        else:state='구성 합산만'
        score=(int(bool(control)),int(cand['axis']=='매출유형'),int(state=='동일 표 검산'),int(not cand['delta']))
        ranked.append((score,dict(cand,status=state)))
    if ranked:
        result.update(max(ranked,key=lambda pair:pair[0])[1])
        if result.get('control'):
            result['controlSection']=grids[result['control'].split(':')[0]][0]['section']
            result['limit']=min((result['unit']*sum(len(x['cells']) for x in result['children']+result['adjust'])+SCALES[grids[result['control'].split(':')[0]][0]['unit']])//2,abs(result['subtotal'])//1000)
    elif failed:
        result.update(failed[0],status='금액 차이')
    return result
def run(w):
    dest=w/'subsegments';allrows={};records=[]
    for c in read(w/'manifest.json'):
        p=dest/'grids'/(c+'.json')
        if not p.exists():continue
        src=read(p);a=src['a'];ps=parents(a)
        if not ps:continue
        grids={}
        for tid,b in src['grids'].items():
            ix=defaultdict(list)
            for k,v in b['cells'].items():
                if v and not re.match(r'^[\d,().% -]+$',v):ix[parentkey(v)].append(k)
            grids[tid]=(b,grid(b),ix)
        checks=[check(a,grids,n,rs) for n,rs in ps]
        allrows[c]=checks
        for z in checks:
            for child in (z.get('children',[])+z.get('adjust',[]) or [{}]):
                records.append([a['company'],c,z['parent'],z['amount'],','.join(z['refs']),z['status'],z.get('axis'),child.get('name'),child.get('amount'),','.join(child.get('cells',[])),z.get('sum'),z.get('delta'),z.get('control'),z.get('subtotal'),z.get('difference'),a['receipt']])
    save(dest/'result.json',allrows)
    save(dest/'verified.json',{c:[r for r in ls if '검산' in r['status']] for c,ls in allrows.items() if any('검산' in r['status'] for r in ls)})
    with (dest/'check.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        wr=csv.writer(fp);wr.writerow('기업 코드 사업부 기존금액 기존셀 상태 기준 하위항목 금액원 공시셀 구성합계 기존금액차이 검산셀 공시소계 소계차이 접수번호'.split());wr.writerows(records)
    with (dest/'verified.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        wr=csv.writer(fp);wr.writerow('기업 코드 사업부 기존금액 기존셀 상태 기준 하위항목 금액원 공시셀 구성합계 기존금액차이 검산셀 공시소계 소계차이 접수번호'.split());wr.writerows(row for row in records if '검산' in row[5])
    print(len(allrows),Counter(z['status'] for checks in allrows.values() for z in checks))
if __name__=='__main__':run(root/sys.argv[1])

