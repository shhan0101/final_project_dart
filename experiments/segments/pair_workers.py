from pair_start import *
def pack(s):
    c=s['c'];ts=s['ts']
    def tables(*ks):
        return {k:[t.unit,t.pre[-115:],t.grid[:12],t.post[:95]] for k in ks for t in [ts[k]]}
    if c==pair[0]:
        return [tables('T11','T28','T32','T191','T213'),dict(source='263Q_CJ_IR_Kor_vf.pdf pp6-8',unit='억원',Q3_only={'CJ제일제당 물류제외':42300,'대한통운':33581,'ENM':11904,'CGV':6881,'프레시웨이':9614,'올리브영':17290,'푸드빌':2632},Q2_only={'올리브영':17977,'푸드빌':2782}),dict(summary=tables('T273'),subs={U[k]['name']:[[n['name'],n['won']] for n in primary(k)] for k in ['000120','097950']})]
    with open('results/theme_first50/NAVER_IR.csv',encoding='utf-8-sig') as f:
        ir={f'I{i}':r[:5] for i,r in enumerate(list(csv.reader(f))[1:])}
    return [dict(consolidated=tables('T7','T14','T123'),standalone=tables('T565')),dict(unit='억원',source='NAVER 3Q26 IR p3',columns='상위,세부,Q1,Q2,Q3',rows=ir),tables('T840')]
def workers(s):
    def one(j):
        return agent(s['c'],54+j,['DART 매출표','IR','종속기업'][j]+' 탐색. 대상에 대한 구성 매출 후보만 선정, 상위 자체 금지. 기간 불충분, 별도, 중복, 특수관계 거래 제외. 범위 다른 자회사 누적은 참고용 표시. 금액 대신 원본 셀 T번호:R행C열 또는 I번호 반환. '+taxonomy+' 혼합은 복수태그, 광고와 콘텐츠는 15, C2C는 13, 클라우드는 4. {"rows":[{"id":0,"label":"","ref":"","tags":[1]}],"risk":""}',dict(plan=s['plan'],target=s['todo'],parents=baseinfo(s),data=data[j]))
    data=pack(s)
    with cf.ThreadPoolExecutor(3) as pool:return dict(board=dict(zip(['dart','ir','subs'],pool.map(one,range(3)))))
def start(c):
    g=graph1();g.add_node('workers',workers);g.add_edge('plan','workers');g.add_edge('workers',END)
    g.compile().invoke(dict(c=c))
if __name__=='__main__':
    with cf.ThreadPoolExecutor(2) as pool:list(pool.map(start,pair))
