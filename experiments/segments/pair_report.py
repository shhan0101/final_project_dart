from pair_start import *
costs=[];detail=[]
for c in pair:
    d=read(out/f'result{c}.json')
    us=[read(f)['usage'] for f in out.glob(c+'_*.json')]
    i=sum(u['input_tokens'] for u in us);o=sum(u['output_tokens'] for u in us)
    w=sum(u['input_tokens_details']['cache_write_tokens'] for u in us);r=sum(u['input_tokens_details']['cached_tokens'] for u in us)
    usd=(.1*(i-w-r)+.125*w+.01*r+.5*o)/1e6
    name=U[c]['name']
    costs.append([name,len(us),i,o,w,r,usd,usd*1400])
    total=sum(n['won'] for n in d['parents']);known=0
    for n,x in zip(d['parents'],d['items']):
        assert n['id']==x['id']
        if n['id'] not in d['todo']:
            detail.append([name,n['name'],n['won'],'상위 유지',n['won'],names[x['tags'][0]],n['source'],'단일 분류' if x['tags']!=[30] else '기타 유지'])
            known+=n['won'];continue
        check=next(z for z in d['checks'] if z['parent']==n['name'])
        for row in d['matched']['rows']:
            if row['parent']!=n['id']:continue
            k=row['ref'];v=d['catalog'][k];tag=names[row['tags'][0]]
            if v['label'].startswith('기타'):tag='기타'
            if check['passed'] and row['tags']!=[0]:known+=v['won']
            detail.append([name,n['name'],n['won'],v['label'],v['won'],tag,k if k[0]=='T' else 'IR p3 '+k,'참고용' if not check['passed'] else '혼합 미배분' if row['tags']==[0] else 'IR 분류'])
        if c==pair[0]:
            v=d['catalog']['T28:R5C3'];b=check['sum_won']+v['won']
            detail.append([name,n['name'],n['won'],v['label'],v['won'],'건설·리조트','T28:R5C3','귀속 불명으로 제외'])
            print('including construction',b,100*(b/n['won']-1))
    print(name,total,known,100*known/total)
costs.append(['합계']+[sum(col) for col in list(zip(*costs))[1:]])
print(costs)
for f,h,rows in [('cost','기업 호출 입력 출력 캐시쓰기 캐시읽기 USD 원화1400',costs),('detail','기업 상위사업부 상위매출원_반복합산금지 항목 금액원 테마 출처 판정',detail)]:
    with open(out/(f+'.csv'),'w',encoding='utf-8-sig',newline='') as fp:
        writer=csv.writer(fp);writer.writerow(h.split());writer.writerows(rows)
