"""Offline replay: A's structural and amount passes for CJ Q3, separate per basis."""
from cj_cd import code,w,dest,source,read,save,Table,clean
from child_check import grid,check,parentkey,amount
from anchor import search
from segment_groups import process
from all_amounts import scan
from collections import Counter,defaultdict
import csv,sys,subprocess,re
from pathlib import Path

base=dest/'replay'
def seed(label,amt,ref,basis):
    return dict(parent=label,amount=amt,unit='백만원',basis=basis,refs=[ref],state='미확정',status='세부 금액 미확보')
def run(tag,rs):
    folder=(base/tag).resolve()
    for sub in ('output','anchor/full'):(folder/sub).mkdir(parents=True,exist_ok=True)
    a=read(w/'output'/(code+'.json'))
    a={k:a[k] for k in ['sha','receipt','statement']}
    a['unit']='백만원'
    save(folder/'output'/(code+'.json'),a)
    save(folder/'universe.json',{code:dict(name='CJ',q3=a['receipt'])})
    counts=scan((folder,code,rs,a['receipt']))
    raw=read(folder/'anchor/full'/(code+'.json'))
    selected=read(w/'segment_scan/grids'/(code+'.json'))['grids']
    grids={**selected,**read(w/'external/grids'/(code+'.json')),**raw}
    grids={t:b for t,b in grids.items() if not b.get('separate')}
    prepared={}
    for tid,b in grids.items():
        ix=defaultdict(list)
        for k,v in b['cells'].items():
            if v and not re.match(r'^[\d,().% -]+$',v):ix[parentkey(v)].append(k)
        prepared[tid]=(b,grid(b),ix)
    opts=search(a,rs,grids)
    grouped=process(dict(a=a,grids=grids,orig=[],expand=True),rs)
    details=[]
    for j,r in enumerate(rs):
        ref=r['refs'][0];tid,k=ref.split(':')
        b,g,_=prepared[tid]
        assert b['unit']=='백만원' and amount(g,k,b['unit'])==r['amount'],(tid,k,r)
        name=r['parent']
        rr=dict(table=tid,value=k,label='',krw=r['amount'],dimensions={x:[] for x in ['매출유형','품목','세부구분']})
        orig=check(a,prepared,name,[rr])
        choices=opts[name]+grouped[j][1]
        if orig.get('control'):choices.append(orig)
        hits=[(t,axis,ks,v)for t,b in raw.items()for idx,axis,ks,v in b['matches'] if idx==j]
        others=[t+':'+ks[0]for t,axis,ks,v in hits if axis=='cell' and t+':'+ks[0]!=ref]
        ranges=Counter(t for t,axis,ks,v in hits if axis!='cell')
        details.append(dict(seed=r,other=others,ranges=ranges,structural=choices,original=orig))
    save(folder/'anchor/result.json',{code:rs})
    subprocess.run([sys.executable,'-X','utf8','amount_review.py',str(folder)],check=True)
    reviewed=read(folder/'anchor/review.json').get(code,[])
    for x in details:x['review']=[r for r in reviewed if r['parent']==x['seed']['parent']]
    save(folder/'details.json',details)
    print(tag,counts,len(grids),len(rs),sum(len(x['structural'])for x in details),len(reviewed))
    return details

if __name__=='__main__':
    parts=read(w/'external/strict.json')[code]
    result=[]
    for field in ['direct','gross']:
        seeds=[seed(p['name'],p[field][1],parts['table']+':'+p[field][0],field)for p in parts['parts'] if p['name']!='기타']
        result+=run(field,seeds)
    rows=list(csv.DictReader((dest/'rows.csv').open(encoding='utf-8-sig')))
    seeds=[seed(r['하위사업'],int(r['백만원'])*1000000,r['D근거셀'],'lower')for r in rows if r['백만원']]
    assert len(seeds)==23
    result+=run('lower',seeds)
    with (base/'compare.csv').open('w',encoding='utf-8-sig',newline='')as f:
        wr=csv.writer(f)
        wr.writerow('기준 사업명 매출백만원 기준셀 다른금액셀 합산후보수 합산후보표 구조후보수 추가검토수'.split())
        for x in result:
            r=x['seed'];wr.writerow([r['basis'],r['parent'],r['amount']//1000000,r['refs'][0],' '.join(x['other']),sum(x['ranges'].values()),str(x['ranges']),len(x['structural']),len(x['review'])])
