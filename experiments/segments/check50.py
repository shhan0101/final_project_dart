from run_added30 import *
for c in added:
 rs=[r for r in rows if r[0]==c]
 if rs and (any(r[10] for r in rs) or c in ['064960','480370','007590']): print(c, [(r[6],r[7],r[10],r[11]) for r in rs][:5])
for c in ['480370','007590','134790']:
 ts=index(dict(code=c))['tables']
 for k,t in list(ts.items())[:90]:
  if t.unit and re.search('매출액|매출유형|품목|매출실적',flat(t.text[:110]+t.pre[-60:])): print(c,k,t.text[:92],t.text[-50:])
