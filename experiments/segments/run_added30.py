import random20 as batch20
from business20 import *
from collections import Counter
dest=Path('results/theme_random50')
sample=read(dest/'sample.json')
fixed=sample['fixed'];cs=sample['codes'];added=cs[len(fixed):]
assert len(set(cs))==len(cs)==50 and len(fixed)==20
batch20.P=dest;batch20.cache20=dest/'api';batch20.cache20.mkdir(exist_ok=True)
def recover(c):
    if not U[c].get('q3') or any(r[0]==c for r in rows):return
    total=read(W/'output'/(c+'.json'))['statement']['TQA']
    for k,t in index(dict(code=c))['tables'].items():
        if '3분기' not in t.text[:90] or '내부거래' not in t.text or t.unit!='백만원':continue
        if len(t.grid)<4 or 'R2C2=매출액' not in t.grid[1]:continue
        group=[];subtotal=0
        for y,line in enumerate(t.grid[2:],3):
            m=re.match(r'R\d+C1=(.*?) R\d+C2=',line)
            if not m:break
            label=m[1];loc=f'R{y}C2';v=amount(t,loc)
            if flat(label)=='소계':
                if subtotal!=v:break
                continue
            if flat(label)=='합계':
                if v==subtotal and abs(total-v)<=len(group)*10**6 and not any(geo(r[6]) for r in group):
                    rows.extend(group)
                return
            subtotal+=v
            group.append([c,U[c]['name'],'조정 포함','',k,'사업부',label,str(v),'','','',k+':'+loc,''])
def prepare30():
    for c in added:recover(c)
    return [c for c in added if U[c].get('q3') and any(r[0]==c for r in rows)]
def run():
    eligible=prepare30()
    print('unavailable',set(added)-set(eligible),flush=True)
    batch(batch20.go,eligible)
    print('not finished',[c for c in eligible if not (dest/(c+'_final.json')).exists()])
if __name__=='__main__':run()

