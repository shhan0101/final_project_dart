from openpyxl import load_workbook
import json
from pathlib import Path
for c in json.loads(Path('results/theme_random20/sample.json').read_text())['codes']:
 w=load_workbook('results/epic_excel/'+c+'.xlsx',read_only=True,data_only=True)
 print(c,[(i,r[1],r[55:58]) for i,r in enumerate(w['FS-Q'].iter_rows(max_row=26,values_only=True),1) if 12<=i and r[1] and (c in ['002390','006840'] or any(x is None for x in r[55:58]) or '기준' in r[1]) and '%' not in str(r[1])][:7]);w.close()
