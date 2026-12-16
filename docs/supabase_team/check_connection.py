"""Run from the directory containing your own .env. No writes."""
from dotenv import dotenv_values
import psycopg

url = dotenv_values(".env", interpolate=False).get("SUPABASE_DB_URL")
if not url:
    raise SystemExit("현재 폴더 .env에서 SUPABASE_DB_URL을 확인하세요.")
try:
    with psycopg.connect(url, sslmode="require", connect_timeout=10) as db:
        db.execute("SET TRANSACTION READ ONLY")
        print("DB 연결 성공")
        rows = db.execute("""
            SELECT table_schema, table_name
            FROM information_schema.tables
            WHERE table_schema IN ('financial','public') AND table_type='BASE TABLE'
            ORDER BY 1,2
        """).fetchall()
        for schema, table in rows:
            print(f"{schema}.{table}")
        print("조회 가능한 테이블 수", len(rows))
except psycopg.Error as err:
    raise SystemExit(f"접속 정보, 네트워크, 권한 확인 필요 ({err.sqlstate or 'connection'})") from None
