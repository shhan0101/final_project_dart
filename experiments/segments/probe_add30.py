from random20 import *
for c in ['088980','012630','317400','034730','030190','007590']:
 print(c,U[c],[(r[6],r[7],r[11]) for r in rows if r[0]==c])
 if c in ['088980','012630','317400']:
  try:ts=index(dict(code=c))['tables']
  except Exception as e:print(str(e));continue
  for k,t in ts.items():
   if (('4,487,68' in t.text or '중요한 조정사항' in t.text or '992,992' in t.text or '매출' in t.text[:90] and int(k[1:])<45) if c!='088980' else ('운용수익' in t.text or '수익' in t.text[:100])):print(k,t.unit,t.text[:98],t.text[-50:])
