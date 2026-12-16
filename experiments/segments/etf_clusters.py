from pathlib import Path
import numpy as np,json,csv,itertools,re
p=Path('results/theme765')
cat=json.loads((p/'catalog.json').read_text(encoding='utf8'))
e,_=json.loads((p/'etf_snapshot.json').read_text(encoding='utf8'))
ids=sorted({x['code'] for x in e})
stocks=sorted({x['c'] for x in e})
nm={x['code']:x['name'] for x in e}
tag={x['code']:x['theme'] for x in e}
sn={x['c']:x['stock'] for x in e}
A=np.zeros((len(ids),len(stocks)))
for x in e:A[ids.index(x['code']),stocks.index(x['c'])]+=x['weight']
assert len(ids)==186 and A.min()>=0 and A.sum(1).min()>0
A=A/A.sum(1)[:,None]*100
S=np.array([np.minimum(a,A).sum(1) for a in A])
def clusters(cut):
 g=[[i] for i in range(len(ids))]
 m=S.copy()
 np.fill_diagonal(m,-1)
 while m.max()>=cut:
  i,j=sorted(np.unravel_index(m.argmax(),m.shape))
  v=(m[i]*len(g[i])+m[j]*len(g[j]))/(len(g[i])+len(g[j]))
  m[i,:]=m[:,i]=v
  m[j,:]=m[:,j]=-1
  m[i,i]=-1
  g[i]+=g[j]
  g[j]=[]
 return sorted([sorted(x) for x in g if x],key=lambda x:(-len(x),x[0]))
def avg(g):return round(np.mean([S[i,j] for i,j in itertools.combinations(g,2)]),1) if len(g)>1 else ''
def top(g):
 a=A[g].mean(0)
 return ', '.join(sn[stocks[j]] for j in a.argsort()[::-1][:3] if a[j]>0)
cuts=[40,50,60]
index={}
for cut in cuts:
 groups=clusters(cut)
 index[cut]={i:k for k,g in enumerate(groups,1) for i in g}
 print(cut,len(groups),sum(len(g)==1 for g in groups))
def save(name,header,rows):
 with (p/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(header.split());w.writerows(rows)
groups=clusters(50)
save('theme_clusters.csv','군집번호 ETF수 평균중복률 평균비중상위3종목 기존태그 ETF목록',([k,len(g),avg(g),top(g),' / '.join(sorted({tag[ids[i]] for i in g})),' · '.join(nm[ids[i]] for i in g)] for k,g in enumerate(groups,1)))
def detail(code,name,mode,category,t):
 if code not in ids:return [code,name,mode,category,t,'편입자료없음']
 i=ids.index(code)
 j=next(x for x in np.argsort(-S[i]) if x!=i)
 return [code,name,mode,category,t,'분석완료',*[index[v][i] for v in cuts],nm[ids[j]],round(S[i,j],2)]
save('theme_cluster_members.csv','ETF코드 상품명 운용방식 분류 기존테마 분석상태 군집40 군집50 군집60 최근접ETF 주식중복률',[detail(*r) for r in cat])
def names(pattern):
 return [i for i,c in enumerate(ids) if re.search(pattern,nm[c])]
pairs=[
 ('게임','게임','미디어·음악','미디어컨텐츠|K-POP|KPOP'),
 ('증권','증권','은행','은행'),
 ('에너지화학','에너지화학','철강','철강'),
 ('화장품·뷰티','화장품|뷰티','생활·필수소비재','생활소비재|필수소비재'),
 ('2차전지 소재·소부장','2차전지(소부장|핵심소재|소재)','2차전지 종합','2차전지(테마|산업|TOP10)'),
 ('반도체 장비·공정','AI반도체소부장$|AI반도체핵심장비|반도체후공정','반도체 종합',' 반도체$| 반도체TOP10$|Fn K-반도체'),
 ('휴머노이드','휴머노이드','로봇 일반',' 로봇액티브'),
 ('SMR','SMR','원자력 일반','원자력$|원자력TOP10|원자력iSelect'),
 ('AI 전력기기','AI전력기기|AI전력TOP10|AI전력핵심설비','전력설비','전력설비투자'),
 ('HBM','HBM','반도체 종합',' 반도체$| 반도체TOP10$|Fn K-반도체')]
out=[]
for a,pa,b,pb in pairs:
 g,h=names(pa),names(pb)
 assert g and h and not set(g)&set(h)
 stable=[len(set(index[v][i] for i in g))==len(set(index[v][i] for i in h))==1 and index[v][g[0]]!=index[v][h[0]] for v in cuts]
 row=[a,len(g),avg(g),b,len(h),avg(h),round(S[np.ix_(g,h)].mean(),1),*stable,top(g),top(h),' · '.join(nm[ids[i]] for i in g),' · '.join(nm[ids[i]] for i in h)]
 print(row[:12])
 out.append(row)
save('theme_split_checks.csv','후보A 수A 내부중복률A 후보B 수B 내부중복률B 집단간중복률 분리40 분리50 분리60 상위종목A 상위종목B 구성ETF_A 구성ETF_B',out)

