"""팀 DB에 읽기 전용으로 접속한다."""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv


def connect():
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    conn = psycopg.connect(os.environ["TEAM_DB_ADMIN_URL"], autocommit=True)
    conn.execute("set session characteristics as transaction read only")
    return conn
