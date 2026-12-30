"""수집 코드를 Vercel에 배포한다. 평일 17:00 예약은 vercel.json에 있다.

- 준비: Vercel CLI 로그인, .env의 SUPABASE_DB_URL(화면에 찍지 않고 이 배포에만 넣음)
- 운영 배포라 예약이 바로 켜진다. 끄려면 vercel schedules disable etf-collect

사용: python scripts/deploy_vercel.py
"""
import os
import shutil
import subprocess
import sys

from dotenv import dotenv_values

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # etf_holdings 폴더
PROJECT = "etf-collect"  # Vercel 프로젝트 이름

if __name__ == "__main__":
    url = dotenv_values(os.path.join(ROOT, ".env")).get("SUPABASE_DB_URL")
    vercel = shutil.which("vercel")
    if not url:
        sys.exit(".env에 SUPABASE_DB_URL이 없음")
    if not vercel:
        sys.exit("Vercel CLI가 없음(npm i -g vercel 뒤 vercel login)")
    if not os.path.isdir(os.path.join(ROOT, ".vercel")):
        subprocess.run([vercel, "link", "--yes", "--project", PROJECT], cwd=ROOT, check=True)
    code = subprocess.run([vercel, "deploy", "--prod", "--yes", "--env", f"SUPABASE_DB_URL={url}"], cwd=ROOT).returncode
    print("배포 완료" if code == 0 else f"배포 실패(코드 {code})")
    sys.exit(code)
