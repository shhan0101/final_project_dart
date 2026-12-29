"""Read-only, post-freeze FS-Q comparison. No extraction imports."""
import sqlite3
from contextlib import closing

PERIODS = ('2026-03','2026-06','2026-09')


def cumulative(values):
    if len(values)!=3 or any(v is None for v in values):
        return '자료 부족'
    return f'{sum(values):,}'


def compare(path, rows):
    if not path.is_file():
        return {}
    result={}
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        for row in rows:
            code=row['code']
            args=(code,*PERIODS)
            totals=db.execute("""SELECT period,total_krw FROM epic_period
                WHERE code=? AND sheet='FS-Q' AND period IN (?,?,?) ORDER BY period""",args).fetchall()
            items,other=[],[]
            total=cumulative([v for _,v in totals])
            if total!='자료 부족':
                items.append(dict(name='전사매출',value=total))
            records=db.execute("""SELECT l.label,l.role,l.section,l.unit,
                     COUNT(DISTINCT v.period),COUNT(v.amount_krw),SUM(v.amount_krw)
                 FROM epic_line l LEFT JOIN epic_value v ON l.code=v.code AND l.sheet=v.sheet
                 AND l.row_no=v.row_no AND v.period IN (?,?,?)
                 WHERE l.code=? AND l.sheet='FS-Q' AND l.role!='metric'
                 GROUP BY l.row_no ORDER BY l.row_no""",(*PERIODS,code))
            for label,role,section,unit,periods,n,amount in records:
                if not periods:
                    continue
                value=f'{amount:,}' if n==3 and periods==3 and unit=='KRW_million' else '자료 부족'
                if role in ('segment','detail','adjustment','mixed'):
                    items.append(dict(name=('↳ ' if role=='detail' else '')+label,value=value))
                else:
                    other.append(dict(name=section+' '+label,value=value))
            note='FS-Q · 2026년 1~3분기 합산 · 원'
            if total=='자료 부족':
                note+=' · 전사매출 자료 부족'
            if not any(i['name']!='전사매출' for i in items):
                note+=' · 비교 가능한 사업부 내역 없음'
            result[code]=dict(note=note,items=items,other=other)
    return result
