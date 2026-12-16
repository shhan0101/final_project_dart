from pair_start import *
from table_search50 import clean
for c in pair:
 s=prepare(dict(c=c));print(c,len(s['ts']),U[c]['q3'])
 pat='물류.{0,5}신유통|건설사업부문' if c==pair[0] else '치지직|멤버십|중개수수료|네이버 플랫폼'
 for k,t in s['ts'].items():
  if re.search(pat,t.text):print(k,t.section,t.unit,re.search('.{0,16}(?:'+pat+').{0,45}',t.text)[0][:90])
