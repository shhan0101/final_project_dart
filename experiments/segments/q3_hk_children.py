"""Evaluate one disclosed child level against external-only parents and Hankyung."""
import csv,re,sys
from collections import Counter
from pathlib import Path
from code765 import root,read

def key(s):
    return re.sub('(사업부문|사업부|사업|부문)$','',re.sub(r'[\s&·/]|및','',s).casefold())

def close(x,y):
    return bool(x is not None and y and abs(x-y)*1000<=abs(y))

def run(w,out):
    anchors=read(w/'anchor/result.json')
    hk=read(w/'fsq.json')
    with (out/'basis_rows.csv').open(encoding='utf-8-sig') as f:
        parents=[r for r in csv.DictReader(f) if r['외부검산원']]
    details=[]; summary=[];used=set()
    for p in parents:
        c=p['코드'];name=p['원문항목'];target=int(p['외부검산원'])
        base=[c,p['기업'],name,target]
        h=hk.get(c,{}).get('rows',[])
        matches=[(n,v) for n,v,i in h if close(v,target) and key(n)==key(name)] if target>0 else []
        hn,hv=matches[0] if len(matches)==1 else ('',None)
        candidates=[r for r in anchors.get(c,[]) if r['parent']==name and r['amount']==target
                    and r['state'] in ('기존 검산','추가 검산') and r.get('split')]
        s=candidates[0]['split'] if len(candidates)==1 else {}
        children=s.get('children',[])
        subtotal=sum(i['amount'] for i in children)
        cells=[k for i in children for k in i['cells']]
        if (len(children)<2 or s.get('adjust') or not cells or len(cells)!=len(set(cells))
            or any((c,k) in used for k in cells) or any(i['amount']<0 or re.search('총매출|내부거래|연결조정',i['name']) for i in children)
            or abs(subtotal-target)>s.get('limit',0) or target<=0):
            children=[]
        status='세부 미확정'
        if children:
            used.update((c,k) for k in cells)
            status='공시 소계만 확인'
            if hv and close(subtotal,hv):
                status='양쪽 정확히 일치' if subtotal==target==hv else '양쪽 허용차 내'
            for i in children:
                details.append(base+[hn,hv,status,i['name'],i['amount'],','.join(i['cells']),p['공시']])
        summary.append(base+[hn,hv,status,len(children),subtotal if children else None,
                             subtotal-target if children else None,subtotal-hv if children and hv else None,p['공시']])
    for filename,tail,rows in [
        ('external_children','세부항목 세부매출원 공시셀 공시',details),
        ('external_child_check','항목수 세부합원 공시대비차이원 한경대비차이원 공시',summary)]:
        with (out/(filename+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(('코드 기업 사업부 공시외부매출원 한경항목 한경금액원 판정 '+tail).split())
            writer.writerows(rows)
    print(Counter(r[6] for r in summary),len(details),len(set(r[0] for r in details)))
    print([(r[1],r[2],r[7]) for r in summary if r[6].startswith('양쪽')])

if __name__=='__main__':run(root/sys.argv[1],Path('results/Q3_sales_tables'))
