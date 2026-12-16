"""Build a separate, offline 50-filing DB without modifying evaluation snapshots."""
from contextlib import closing
import sqlite3
from luna50 import HERE, read, c


def main():
    sample=read(HERE/'answer50/sample.csv')
    dest=c.out/'weights50_q3'
    dest.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(dest/'segments.sqlite')) as db:
        c.collect_batch(db,dest,c.read_json('themes.json'),*c.read_xbrl(sample),{},None,{},
                        'offline',True,None,frozenset(),sample)
        print(db.execute('SELECT weight_basis,count(distinct receipt),count(*) FROM segment_weights GROUP BY weight_basis').fetchall())
        assert not db.execute('SELECT receipt FROM segment_weights WHERE denominator_krw!=0 GROUP BY receipt HAVING abs(sum(segment_weight)-1)>1e-8').fetchall()


if __name__=='__main__':
    main()
