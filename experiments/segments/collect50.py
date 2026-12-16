from run_added30 import *
from pair_tree import FinalOutput
from shutil import copyfile
old=Path('results/theme_random20')
def collect():
    eligible=prepare30()
    orig=read(old/'business_dart.json');result=dict(orig)
    costs=[]
    with open(dest/'detail.csv','w',encoding='utf-8-sig',newline='') as fp:
        wr=csv.writer(fp);wr.writerows(csv.reader((old/'detail.csv').read_text(encoding='utf-8-sig').splitlines()))
        for c in added:
            x=read(dest/(c+'_context.json'));f=dest/(c+'_refined.json')
            z=read(f if f.exists() else dest/(c+'_final.json'))
            FinalOutput.model_validate({k:z[k] for k in FinalOutput.model_fields})
            if c not in eligible:
                result[c]=['펀드 IR',[],[],'DART 사업부 표가 없어 펀드의 1~9월 비연결 수익을 참고로 표시합니다.']
            elif f.exists():
                result[c]=['품목',z['groups'],[],'사업부·품목별 매출표로 재검산했습니다.'+(' 클린룸은 백만원 단위 공시 소계와 세부합 간 100만원 차이가 있습니다.' if c=='480370' else '')]
            else:
                kind,d,adj,msg=extract(c)
                d=[r for r in d if not (r[0]=='부문 매출액' and not r[1])]
                if '조정 전' in msg:msg='비교표는 조정 전 매출을 사용하고 테마 표는 조정 후 매출을 사용합니다.'
                if c=='034730':msg='계열사별 조정액은 총액에서 한 번만 차감합니다. 테마 금액은 조정 전 기준입니다.'
                result[c]=[kind,d,adj,msg]
            url=x.get('source') if c not in eligible else 'https://dart.fss.or.kr/dsaf001/main.do?rcpNo='+U[c]['q3']
            for v in z['rows']:
                wr.writerow([z['company'],c,v['business'],v['label'],v['won'],v['tag'],v['theme'],v['method'],v['ref'],z['reasons'][v['ref']],url])
            us=[read(k)['usage'] for k in (dest/'api').glob(c+'_*.json')]
            i,o,w,r=[sum(u.get(key,u['input_tokens_details'].get(key,0)) for u in us) for key in ['input_tokens','output_tokens','cache_write_tokens','cached_tokens']]
            usd=(.1*(i-w-r)+.125*w+.01*r+.5*o)/1e6
            costs.append([z['company'],c,len(us),i,o,usd,usd*1400])
    batch20.writecsv('cost.csv','기업 코드 호출 입력 출력 USD 추정원',costs)
    print('cost', [sum(r[i] for r in costs) for i in range(2,7)])
    save(dest/'business_dart.json',result)
if __name__=='__main__':collect()
