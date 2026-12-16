"""Post-extraction comparison. Never match segments using the amounts."""
import unicodedata,re,csv
from collections import defaultdict,Counter
def key(s):
    return re.sub(r'\s+','',unicodedata.normalize('NFKC',s)).casefold()
def named(d):
    left=defaultdict(list);right=defaultdict(list);names={}
    for n,v,t,k,seg,typ,item,ch,adj in d['s']:
        label=seg or n.split(' › ')[0]
        if adj:label=adj
        z=key(label)
        if adj or re.search('연결조정|내부거래조정|내부거래제거|부문간제거',z):z='@'+z
        names[z]=label
        left[z].append(int(v))
    for n,v,i in d['h']:
        z=key(n)
        if re.search('연결조정|내부거래조정|내부거래제거|부문간제거',z):z='@'+z
        names.setdefault(z,n)
        right[z].append(int(v) if v else None)
    rows=[]
    for z in names:
        a,b=left[z],right[z]
        x=sum(a) if a else None
        y=sum(b) if b and None not in b else None
        delta=x-y if x!=None and y!=None else None
        status='공시만' if not b else '한경만' if not a else '금액 없음' if delta==None else '일치' if abs(delta)*1000<=abs(y) else '차이'
        rows.append([names[z],len(a),len(b),*[str(n) if n!=None else '' for n in (x,y,delta)],status,z.startswith('@')])
    core=[r for r in rows if not r[-1]]
    count=Counter(r[-2] for r in core)
    if not d['s'] or not d['h'] or not core or not any(r[2] for r in core) or not any(r[1] for r in core):status='비교 불가'
    elif count['차이']:status='금액 차이'
    elif count['일치']==len(core):status='전부 일치'
    elif count['일치']:status='일부 일치'
    else:status='대응 미확인'
    return dict(status=status,rows=rows,n=len(core),ok=count['일치'],diff=count['차이'])
def audit(items,w):
    for d in items:d['seg']=named(d)
    with (w/'named.csv').open('w',encoding='utf-8-sig',newline='') as fp:
        wr=csv.writer(fp);wr.writerow('회사 코드 합계판정 분류 항목판정 명칭 추출행 한경행 추출원 한경원 차이원 대조 조정'.split())
        for d in items:
            for r in d['seg']['rows'] or [['']*8]:wr.writerow([d['기업'],d['코드'],d['합계판정'],d['분류'],d['seg']['status'],*r])
    a=[d for d in items if d['합계판정']=='합계 일치']
    for subset in [a,[d for d in a if d['분류']=='사업부'],[d for d in a if d['분류']=='사업부' and d['seg']['n']>=2 and d['seg']['ok']+d['seg']['diff']==d['seg']['n']]]:
        print(len(subset),Counter(d['seg']['status'] for d in subset))
    print('diff only',sum(d['seg']['status']=='금액 차이' and d['seg']['ok']+d['seg']['diff']==d['seg']['n'] for d in a))

