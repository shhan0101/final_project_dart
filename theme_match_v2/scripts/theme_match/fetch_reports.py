"""DART 정기보고서를 받아 테마 매칭에 쓸 세 절만 저장한다.

입력: 사업부 CSV(company_code, period)
출력: 01_data/raw/dart/ 원문 zip
      01_data/processed/theme_eval/report_parts/<회사>_<기간>.json
사용: python scripts/theme_match/fetch_reports.py <사업부 CSV>
"""
import csv, io, json, re, sys, time, zipfile
from pathlib import Path
import requests
from dotenv import dotenv_values
from report_parts import extract_parts

API = "https://opendart.fss.or.kr/api"
ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "01_data/raw/dart"
OUT = ROOT / "01_data/processed/theme_eval/report_parts"


def end(period):
    """기간 → 보고서 이름의 기준월. 2026-09 → 2026.09, 2026-H1 → 2026.06"""
    y, m = period.split("-")
    return f"{y}.{'06' if m == 'H1' else m}"


def key():
    return dotenv_values(ROOT / ".env")["DART_API_KEY"]


def get(path, **params):
    r = requests.get(f"{API}/{path}", params={"crtfc_key": key(), **params}, timeout=60)
    r.raise_for_status()
    return r


def corp_codes():
    """종목코드 → DART 고유번호."""
    f = RAW / "corpCode.zip"
    if not f.exists():
        f.write_bytes(get("corpCode.xml").content)
    xml = zipfile.ZipFile(f).read("CORPCODE.xml").decode("utf-8")
    pairs = (re.search(r"<corp_code>(\d+)</corp_code>.*<stock_code>\s*(\w*)\s*</stock_code>", b, re.S) for b in xml.split("</list>"))
    return {m.group(2): m.group(1) for m in pairs if m and m.group(2)}


def find_report(corp, period):
    """그 기간 정기보고서의 접수번호. 정정이 있으면 가장 최근 것, 없으면 None."""
    j = get("list.json", corp_code=corp, bgn_de=end(period).replace(".", "") + "01", end_de=time.strftime("%Y%m%d"), pblntf_ty="A", page_count=100).json()
    if j["status"] not in ("000", "013"):
        raise RuntimeError(f"list.json {j['status']} {j['message']}")
    hits = [x for x in j.get("list", []) if re.search(rf"(분기|반기|사업)보고서 \({re.escape(end(period))}\)", x["report_nm"])]
    return max(hits, key=lambda x: x["rcept_no"])["rcept_no"] if hits else None


def main_xml(rcept):
    """보고서 본문 XML. 받아 둔 원문이 있으면 다시 받지 않는다."""
    f = RAW / f"{rcept}.zip"
    if not f.exists():
        data = get("document.xml", rcept_no=rcept).content
        zipfile.ZipFile(io.BytesIO(data))  # 오류 응답이면 zip이 아니라서 여기서 실패한다
        f.write_bytes(data)
        time.sleep(0.5)
    z = zipfile.ZipFile(f)
    name = f"{rcept}.xml" if f"{rcept}.xml" in z.namelist() else max(z.namelist(), key=lambda n: z.getinfo(n).file_size)
    return z.read(name).decode("utf-8", errors="replace")


def main(sample):
    RAW.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    pairs = sorted({(r["company_code"], r["period"]) for r in csv.DictReader(open(sample, encoding="utf-8-sig"))})
    codes, t0, fails, missing = corp_codes(), time.time(), [], {}
    for code, period in pairs:
        try:
            corp = codes.get(code) or (_ for _ in ()).throw(RuntimeError("DART 고유번호 없음"))
            rcept = find_report(corp, period) or (_ for _ in ()).throw(RuntimeError(f"정기보고서 ({end(period)}) 없음"))
            parts = extract_parts(main_xml(rcept))
            (OUT / f"{code}_{period}.json").write_text(json.dumps(
                {"company_code": code, "period": period, "rcept_no": rcept, "parts": parts}, ensure_ascii=False, indent=1), encoding="utf-8")
            for n, t in parts.items():
                if t is None: missing.setdefault(n, []).append(code)
        except Exception as e:
            fails.append((code, period, f"{type(e).__name__}: {e}"))
    print(f"대상 {len(pairs)} / 성공 {len(pairs) - len(fails)} / 실패 {len(fails)} / {time.time() - t0:.0f}초")
    for f in fails: print("실패", *f)
    for n, cs in missing.items(): print(f"부분 없음 [{n}] {len(cs)}곳: {', '.join(cs)}")


if __name__ == "__main__":
    main(sys.argv[1])
