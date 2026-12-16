"""Offline source audit, without revising the frozen extraction or using Epic."""
from segment_only50 import DEST,Filing,sample,evidence,path,validate,check_total,number,c
from loop_docs import load
from collections import Counter
import csv,re
def row_has(t,k,pattern):
    return any(k in r and any(re.search(pattern,c.compact(t.cells.get(h,''))) for h in r) for r in t.grid)
def reconcile_scope(t,selected,standalone,consolidated):
    # Check a subtotal + explicit adjustments in the same column against a printed total.
    if abs(selected-standalone)<=t.scale or not consolidated:return None
    for row in t.grid:
        for col,k in enumerate(row):
            if not k or number(t,k)!=selected or not row_has(t,k,'合計|합계|총계'):continue
            if abs(selected-consolidated)<=t.scale:
                return k,'',0,k,selected
            for r in t.grid:
                if len(r)<=col or not r[col] or not row_has(t,r[col],r'연결조정|내부거래제거'):continue
                v=number(t,r[col])
                if v is None or abs(selected+v-consolidated)>t.scale:continue
                for total in t.grid:
                    if len(total)>col and total[col] and number(t,total[col])==selected+v and row_has(t,total[col],'합계|총계'):
                        return k,r[col],v,total[col],selected+v
    return None
def audit():
    out=[];selected_rows=[];checks=[]
    for d in sample():
        f=Filing(d['code']);check_total(f);evidence(f)
        a=load(path(d['code'],'segment'))['answer']
        status,rows,reason=validate(f,a)
        src='T%s:%s'%tuple(f.d['source'])
        prefix=[d['code'],d['name'],d['receipt']]
        selected=None;diff=None;scope=None;other=None;witness='';extra=''
        if rows or status=='합계 불일치':
            names=[];amounts=[];tables=set()
            for g in a['rows']:
                for ref in g['cells']:
                    n,k=ref.split(':');n=int(n[1:]);tables.add(n);t=f.table(n)
                    v=number(t,k);amounts.append(v)
                    tags=t.attrs.get(k,{})
                    ctx=tags.get('ACONTEXT','')
                    assert not ctx or (ctx.startswith('CFY2026dTQA_') and 'SeparateMember' in ctx)
                    typ=tags.get('ACODE','')
                    label=' / '.join(dict.fromkeys(t.cells.get(r[0],'') for r in t.grid if k in r))
                    if status=='사업부 검산' and not g['adjustment']:
                        assert re.search('Revenue',typ) or re.search('수익|매출',label)
                    selected_rows.append(prefix+[status,g['label'],g['adjustment'],ref,t.cells[k],t.scale,v,label,typ])
            selected=sum(amounts);diff=selected-f.target
            witness=','.join('T'+str(n) for n in sorted(tables))
            if rows:
                assert selected==sum(z['krw'] for z in rows)
                if status=='사업부 검산':
                    main=[z for z in rows if not z['adj']]
                    for z in main:checks.append(prefix+[z['name'],z['krw'],','.join(z['cells'])])
                extra=' / '.join(z['name']+' '+str(z['krw']) for z in rows if z['adj'])
            elif len(tables)==1:
                m=c.locate(f.s,'ifrs-full_Revenue')[1]
                if m:
                    scope=int(c.amount(m[2])*m[3])
                    result=reconcile_scope(t,selected,f.target,scope)
                    if result:
                        sub,adj,v,total,other=result
                        extra=f'T{n}:{sub} + {adj or "0"} ({v}원) = T{n}:{total}, 연결 T{m[0]}:{m[1]} 대비 {other-scope}원'
                        reason='연결조정 전 합계를 별도 매출로 선택' if adj else '연결 매출 합계 선택'
                        if '매출유형' in c.compact(''.join(t.cells.get(k,'') for k in t.grid[0])) and '품목별' in c.compact(t.preceding):
                            reason+=' / 품목표 매출유형을 사업부로 선택'
        if status=='근거 미확정':
            refs=re.findall(r'.{0,10}영업부문과 관련.{0,80}',f.note)
            if refs:extra=refs[0]
        out.append(prefix+[status,src,f.target,witness,selected,diff,scope,other,reason,extra])
    assert len(out)==50
    for name,header,data in [
        ('audit','code,company,receipt,status,source,standalone_krw,tables,selected_krw,delta_krw,consolidated_krw,table_net_krw,reason,additional_evidence',out),
        ('source_cells','code,company,receipt,status,label,is_adjustment,cell,raw,unit,krw,row_header,metric',selected_rows),
        ('verified_divisions','code,company,receipt,division,krw,cells',checks)]:
        with (DEST/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(header.split(','));w.writerows(data)
    print(Counter(x[3] for x in out),len(checks))
    print([x[1:] for x in out if x[3]=='합계 불일치'])
if __name__=='__main__':audit()
