"""Publish a single hash-pinned snapshot. Never replace an existing table."""
import csv
import hashlib
import io
import sys
import psycopg
from dotenv import dotenv_values

from pipeline_paths import SEGMENTS as BASE, DETAIL_CSV
SHA = '1a2bec51dcbf9e49266889e77032d0eed33b1ec91a5a176d04832f72bf42b91b'
TABLE = 'financial.dart_revenue_detail_33'


def main():
    raw = DETAIL_CSV.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError('snapshot hash mismatch')
    reader = csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''))
    cols = next(reader)
    types = ['bigint' if k.endswith('_krw') or k=='row_id' else 'text' for k in cols]
    rows = [tuple(None if not v else int(v) if t=='bigint' else v
                  for v,t in zip(row,types,strict=True)) for row in reader]
    if len(rows)!=215 or len({r[1] for r in rows})!=33:
        raise ValueError('unexpected coverage')
    if sys.argv[1:] != ['--upload']:
        print('Validated snapshot', SHA)
        return

    def verify(db):
        if db.execute(f'SELECT * FROM {TABLE} ORDER BY row_id').fetchall() != rows:
            raise ValueError('DB snapshot differs')

    url = dotenv_values(BASE.parent.parent/'.env', interpolate=False)['SUPABASE_DB_URL']
    with psycopg.connect(url,sslmode='require',connect_timeout=12) as db:
        if not db.execute('SELECT to_regclass(%s)', (TABLE,)).fetchone()[0]:
            fields = ', '.join(f'{k} {t}' for k,t in zip(cols,types))
            db.execute(f'CREATE TABLE {TABLE} ({fields}, PRIMARY KEY(row_id))')
            db.execute(f'ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY')
            db.execute(f'REVOKE ALL ON {TABLE} FROM PUBLIC, anon, authenticated')
            db.execute(f"COMMENT ON TABLE {TABLE} IS 'DART 2026Q3 YTD CJ flow. Snapshot SHA256 {SHA}. Only product/detail rows carry detail_revenue_krw. Partial coverage.'")
            for col, note in {
                'company_total_krw':'전사 누적액. 회사별 반복되므로 합산 금지',
                'segment_revenue_krw':'선택표 부문 금액 및 조정. 하위 매출과 중복',
                'detail_revenue_krw':'선택표 제품 또는 사업부 하위 매출. 그룹 외부매출 여부는 별도 확인',
                'reference_krw':'자회사 참고액 또는 미확정 원문 행. 합산 제외',
                'gap_krw':'선택표 구성 금액 합계와 전사 누적액의 차이. 회사별 반복',
                'unallocated_krw':'하위 항목으로 세분화하지 못한 부문 금액'
            }.items():
                db.execute(f"COMMENT ON COLUMN {TABLE}.{col} IS '{note}'")
            with db.cursor().copy(f'COPY {TABLE} FROM STDIN') as copy:
                for row in rows:
                    copy.write_row(row)
        verify(db)
        db.commit()
        verify(db)
        print(db.execute(f'''SELECT count(*), count(distinct stock_code),
            count(detail_revenue_krw), count(distinct stock_code) filter(where detail_revenue_krw is not null)
            FROM {TABLE}''').fetchone(), 'verified', SHA)


if __name__ == '__main__':
    try:
        main()
    except psycopg.Error as e:
        sys.exit(f'{type(e).__name__} {e.sqlstate}')
