from tf50 import *
cs=read(Path('results/theme_random20/sample.json'))['codes']
for c in cs[2:]:
 rs=[r for r in rows if r[0]==c];print(c,' '.join(r[6]+':'+r[7] for r in rs if int(r[7])<=0 or '제거' in r[6]),set(r[2] for r in rs))
 if not rs:
  ts=index(dict(code=c))['tables']
  for k,t in ts.items():
   if re.search('영업부문|보고부문|부문별|5,104,377',t.text[:1100]+t.pre[-90:]) and '영업' in t.text:print(k,t.unit,t.text[:160])
