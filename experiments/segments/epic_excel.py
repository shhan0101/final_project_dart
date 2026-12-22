"""Assisted FS Core export. No account storage or private API calls."""
import argparse
import csv
import hashlib
from functools import lru_cache
from html import unescape
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from zipfile import BadZipFile

from openpyxl import load_workbook
from playwright.sync_api import BrowserContext, Download, Error, Page, TimeoutError as PageTimeout, sync_playwright

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results" / "epic_excel"
SITE = "https://bigfinance.co.kr"
FINANCIAL_ITEM = re.compile(
    r"매출|영업이익|영업수익|이자수익|순이자|손익|Revenue|임대료?수익|배당금?수익|"
    r"운용수익|투자수익|수익총계|자산총계|부채총계|자본총계|당기순이익|당기순손실|순자산총액",
    re.I,
)
KIND = "https://kind.krx.co.kr/corpgeneral/corpList.do?method=download&marketType="
MARKETS = {"kospi": ("stockMkt", "유가", 700), "kosdaq": ("kosdaqMkt", "코스닥", 1500)}

# Learn one visible control after the user has completed login.
PICK = """
() => {
  window.__epicPick = null;
  document.addEventListener('click', event => {
    if (!event.isTrusted) return;
    const el = event.target.closest('button, [role=button], a, img, svg') || event.target;
    const parts = [];
    for (let n=el; n && n!==document.body; n=n.parentElement) {
      const i = Array.from(n.parentElement.children).indexOf(n)+1;
      parts.unshift(n.localName + ':nth-child(' + i + ')');
    }
    window.__epicPick = ['body > '+parts.join(' > '), el.cloneNode(true).outerHTML];
  }, true);
}
"""


def companies() -> dict[str, str]:
    with (ROOT / "kospi200/members.csv").open(encoding="utf-8-sig") as src:
        return {row["code"]: row["name"] for row in csv.DictReader(src)}


def parse_market(html: str, expected: str) -> dict[str, str]:
    members = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.I | re.S):
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.I | re.S)
        if not cells:
            continue
        name, market, code = [unescape(v).strip() for v in cells[:3]]
        if market != expected or not name or not re.fullmatch("[0-9A-Z]{6}", code) or code in members:
            raise ValueError(f"KIND 상장법인 목록 확인 필요: {market} {code} {name}")
        members[code] = name
    if not members:
        raise ValueError("KIND 상장법인 목록이 비어 있습니다.")
    return dict(sorted(members.items()))


def market_companies(key: str) -> dict[str, str]:
    query, expected, minimum = MARKETS[key]
    with urlopen(KIND + query, timeout=30) as response:
        members = parse_market(response.read().decode("cp949"), expected)
    if len(members) < minimum:
        raise ValueError(f"KIND {expected} 목록이 불완전합니다.")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with (OUT.parent / f"{key}_members.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["code", "name"])
        writer.writerows(members.items())
    return members


def company_path(page: Page, code: str) -> str:
    url = urlsplit(page.url)
    if url.scheme != "https" or url.netloc not in {"bigfinance.co.kr", "www.bigfinance.co.kr"}:
        return ""
    if not re.fullmatch(rf"/company/(?:[a-z_-]+/)*A?{code}(?:/[a-z0-9_/-]*)?", url.path, re.I):
        return ""
    return url.path


def display_names() -> dict[tuple[str, str], str]:
    names = {("261780", "아리바이오LAB"): "아리바이오랩"}
    for market in ("kospi", "kosdaq"):
        source = ROOT / f"results/{market}_display_names.csv"
        if source.is_file():
            with source.open(encoding="utf-8-sig") as src:
                names.update({(r["code"], r["name"]): r["display"] for r in csv.DictReader(src)})
    return names


def report_timeout(code: str, stage: str, exc: Exception) -> None:
    message = f"{code} {stage} - {str(exc).splitlines()[0]}"
    print(message, flush=True)
    with (OUT.parent / "epic_timeouts.log").open("a", encoding="utf-8") as log:
        print(time.strftime("%Y-%m-%d %H:%M:%S"), message, file=log)


def wait_visible(locator, description: str, timeout: int) -> None:
    try:
        locator.filter(visible=True).first.wait_for(timeout=timeout)
    except PageTimeout as exc:
        raise PageTimeout(f"{description} 확인 시간 초과") from exc


class NoFinancialData(ValueError):
    pass


def check_page(page: Page, code: str, name: str) -> None:
    if not company_path(page, code):
        raise ValueError("종목 주소를 확인하세요. 로그인이나 화면 전환이 필요합니다.")
    label = page.get_by_text(name, exact=False)
    alias = display_names().get((code, name))
    if alias:
        label = label.or_(page.get_by_text(alias, exact=False))
    wait_visible(label, f"회사명 {name}" + (f" 또는 {alias}" if alias else ""), 30000)
    wait_visible(page.get_by_text(re.compile(r"^FS\s*Core$", re.I)), "FS Core 메뉴", 30000)
    try:
        financial = page.get_by_text(FINANCIAL_ITEM).filter(visible=True)
        missing = page.get_by_text("관련 데이터가 없습니다", exact=True).filter(visible=True)
        wait_visible(financial.or_(missing), "재무 항목 (Table 탭)", 45000)
        if not financial.count():
            # Some tables show an empty placeholder briefly while loading.
            try:
                financial.first.wait_for(state="visible", timeout=5000)
            except PageTimeout:
                if (company_path(page, code).lower().endswith(("/fscore", "/fs-core"))
                        and missing.count() and not financial.count()
                        and not page.get_by_role("button", name="데이터 다운로드").filter(visible=True).count()):
                    raise NoFinancialData("FS Core에 관련 데이터가 없습니다") from None
                wait_visible(financial, "재무 항목 (Table 탭)", 40000)
    except PageTimeout as exc:
        cells = page.locator("td:visible, [role=gridcell]:visible, [role=cell]:visible").count()
        download = page.get_by_role("button", name="데이터 다운로드").filter(visible=True).count()
        empty = page.get_by_text(re.compile(r"(?:데이터|자료)(?:가|는)?\s*(?:없|존재하지)|no data", re.I)).filter(visible=True).count()
        raise PageTimeout(
            f"{exc} / 감지한 표 셀 {cells}개 / 데이터 다운로드 버튼 {download}개 / "
            f"자료 없음 안내 {'감지' if empty else '미감지'}"
        ) from exc
    if not company_path(page, code):
        raise ValueError("화면이 다른 주소로 전환되었습니다.")


def first_table(context: BrowserContext, code: str, name: str, allow_skip=False, reuse=None) -> Page | None:
    options = "S 다음 종목 / Q 종료" if allow_skip else "Q 종료"
    while True:
        previous, reuse = reuse, None
        answer = "" if previous is not None else input(f"로그인 후 Enter → {name}({code}) 확인 ({options}): ")
        if allow_skip and answer.strip().lower() == "s":
            return None
        if answer.strip().lower() == "q":
            raise SystemExit("사용자 종료")
        # Flush events from tabs opened while the console was waiting for input.
        tabs = context.pages
        if not tabs:
            raise ValueError("브라우저 창이 닫혔습니다. 다시 실행하세요.")
        stage = "기업 탭 확인"
        try:
            tabs[-1].title()
            matches = [p for p in reversed(context.pages) if company_path(p, code)]
            table = next((p for p in matches if "dashboard" not in p.url.lower()), None)
            if previous is not None and not matches:
                stage = "다음 종목 FS Core 접속"
                print(f"재무표 확인 중 {name} ({code})", flush=True)
                response = previous.goto(f"{SITE}/company/A{code}/fsCore", wait_until="domcontentloaded", timeout=60000)
                if not response or not response.ok or not company_path(previous, code):
                    raise ValueError("기업 화면 접속 실패. 로그인 상태를 확인하세요.")
                table = previous
            if table is None:
                dashboard = matches[0] if matches else context.new_page()
                if not matches:
                    stage = "기업 화면 접속"
                    dashboard.goto(f"{SITE}/company/A{code}/dashboard", wait_until="domcontentloaded", timeout=60000)
                dashboard.bring_to_front()
                stage = "FS Core 메뉴 클릭"
                dashboard.get_by_text(re.compile(r"^FS\s*Core$", re.I)).filter(visible=True).first.click(timeout=30000)
                stage = "FS Core 화면 전환"
                dashboard.wait_for_url(lambda u: "dashboard" not in u.lower(), timeout=45000)
                table = dashboard
            if table is not None and company_path(table, code):
                stage = "재무표 확인"
                table.bring_to_front()
                check_page(table, code, name)
                print("종목 화면 확인", company_path(table, code))
                return table
        except NoFinancialData as exc:
            exc.page = table
            raise
        except (Error, ValueError) as exc:
            if not context.pages:
                raise ValueError("브라우저가 닫혔습니다. 다시 실행하세요.") from None
            report_timeout(code, stage, exc)
        paths = [urlsplit(p.url).path for p in context.pages if p.url.startswith(SITE + "/company/")]
        print("확인된 기업 경로:", ", ".join(paths) or "없음")
        print(f"창을 닫지 말고 {name} → FS Core → Table을 열고 콘솔에서 Enter를 누르세요.")


def first_download(page: Page, code: str, name: str, dest: Path) -> None:
    path = company_path(page, code)
    if not path or path.lower().endswith("/dashboard"):
        raise ValueError("FS Core 전용 주소를 확인하세요.")
    with page.expect_download(timeout=120000) as pending:
        page.evaluate(PICK)
        page.evaluate("""() => {
            const note = document.createElement('div');
            note.dataset.epicReady = 'true';
            note.textContent = '준비 완료 · 지금 Table의 엑셀 다운로드 버튼을 클릭하세요';
            note.style.cssText = 'position:fixed;bottom:18px;left:50%;transform:translateX(-50%);z-index:2147483647;background:#065f46;color:white;padding:12px 20px;border-radius:8px;pointer-events:none';
            document.body.appendChild(note);
            setTimeout(() => note.remove(), 120000);
        }""")
        print("준비 완료. Table의 엑셀 다운로드 버튼을 클릭하세요. (2분 대기)", flush=True)
    page.evaluate("() => document.querySelector('[data-epic-ready]')?.remove()")
    if company_path(page, code) != path:
        raise ValueError("다운로드 중 종목 주소가 바뀌어 저장하지 않았습니다.")
    check_page(page, code, name)
    save_file(pending.value, dest)


@lru_cache(maxsize=2048)
def file_digest(path: Path, mtime_ns: int) -> bytes:
    return hashlib.sha256(path.read_bytes()).digest()


def save_file(item: Download, dest: Path) -> None:
    if not item.suggested_filename.lower().endswith(".xlsx"):
        raise ValueError("xlsx 형식이 아닙니다. 엑셀 버튼을 확인하세요.")
    tmp = dest.with_suffix(".partial.xlsx")
    try:
        item.save_as(tmp)
        book = load_workbook(tmp, read_only=True, keep_links=False)
        try:
            if not any(FINANCIAL_ITEM.search(str(v))
                       for sheet in book for row in sheet.iter_rows(max_row=300, values_only=True)
                       for v in row if v is not None):
                raise ValueError("재무 항목이 없는 파일입니다.")
        finally:
            book.close()
        digest = hashlib.sha256(tmp.read_bytes()).digest()
        for old in dest.parent.glob("[0-9A-Z]" * 6 + ".xlsx"):
            if file_digest(old, old.stat().st_mtime_ns) == digest:
                raise ValueError(f"{old.name}와 동일한 파일입니다. 종목 전환을 확인하세요.")
        if dest.exists():
            raise FileExistsError(dest)
        tmp.rename(dest)
        print("저장 완료", dest)
    finally:
        tmp.unlink(missing_ok=True)


def repeat(page: Page, path: str, code: str, name: str, pick: list[str], dest: Path) -> None:
    response = page.goto(SITE + path, wait_until="domcontentloaded", timeout=60000)
    if response is None or not response.ok or urlsplit(page.url).path != path:
        raise ValueError("접근 제한 또는 페이지 변경으로 중지합니다.")
    check_page(page, code, name)
    button = page.locator(pick[0])
    button.wait_for(state="visible", timeout=30000)
    if button.evaluate("el => el.outerHTML") != pick[1]:
        raise ValueError("엑셀 버튼 구성이 달라 중지합니다.")
    with page.expect_download(timeout=90000) as result:
        button.click(timeout=15000)
    save_file(result.value, dest)


def wait_for_previous(pid: int, page: Page) -> None:
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x100000, False, pid)
    if not handle:
        if ctypes.get_last_error() == 87:
            return
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        print("코스피 실행 종료 대기 중. 종료되면 자동으로 이어받습니다.", flush=True)
        while True:
            result = kernel.WaitForSingleObject(handle, 0)
            if result == 0:
                return
            if result != 258:
                raise ctypes.WinError(ctypes.get_last_error())
            page.wait_for_timeout(3000)
    finally:
        kernel.CloseHandle(handle)


def main() -> None:
    parser = argparse.ArgumentParser(description="FS Core 엑셀 저장")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--codes", nargs="+")
    group.add_argument("--all", action="store_true", help="코스피200 전체 (기본값)")
    market = parser.add_mutually_exclusive_group()
    market.add_argument("--resume-both", dest="market", action="store_const", const="both", help="기존 두 시장 목록 이어받기")
    market.add_argument("--kospi", dest="market", action="store_const", const="kospi", help="KIND 유가증권시장 전체 상장법인")
    market.add_argument("--kosdaq", dest="market", action="store_const", const="kosdaq", help="KIND 코스닥 전체 상장법인")
    parser.add_argument("--plan", action="store_true", help="엑셀 다운로드 없이 대상 목록 확인")
    parser.add_argument("--browser", choices=["msedge", "chrome"], default="msedge")
    parser.add_argument("--after-pid", type=int, help="첫 파일 확인 후 이전 다운로드 프로세스 종료까지 대기")
    args = parser.parse_args()
    out = OUT.with_name("epic_excel_kosdaq") if args.market == "kosdaq" else OUT
    folders = {}
    if args.market == "both":
        members = {}
        for key, folder in [("kospi", OUT), ("kosdaq", OUT.with_name("epic_excel_kosdaq"))]:
            with (OUT.parent / f"{key}_members.csv").open(encoding="utf-8-sig") as src:
                rows = list(csv.DictReader(src))
            saved = list(folder.glob("??????.xlsx"))
            last = max(saved, key=lambda p: p.stat().st_mtime_ns).stem if saved else ""
            for row in sorted(rows, key=lambda r: r["code"] <= last):
                code = row["code"]
                if not re.fullmatch("[0-9A-Z]{6}", code) or code in members:
                    raise ValueError(f"종목코드 확인 필요: {code}")
                members[code] = row["name"]
                folders[code] = folder
        members = dict(sorted(members.items(), key=lambda pair: "스팩" in pair[1]))
    else:
        members = market_companies(args.market) if args.market else companies()
        folders = dict.fromkeys(members, out)
    codes = list(members) if args.codes is None else list(dict.fromkeys(args.codes))
    if any(c not in members for c in codes):
        parser.error("선택한 시장 목록에 없는 종목코드입니다.")
    todo = [c for c in codes if not (folders[c] / f"{c}.xlsx").exists()]
    print(f"대상 {len(codes)}개사 / 기존 파일 {len(codes)-len(todo)}개 / 받을 기업 {len(todo)}개사", flush=True)
    if args.plan:
        for code in todo:
            print(code, members[code])
        return
    if not todo:
        print("이미 저장된 종목입니다.", out)
        return
    first = todo[0]
    for folder in set(folders.values()):
        folder.mkdir(parents=True, exist_ok=True)
    display = display_names().get((first, members[first]), members[first])
    print(f"[1/{len(todo)}] {display} ({first})", flush=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.browser, headless=False)
        context = browser.new_context(accept_downloads=True, viewport={"width": 1650, "height": 950})
        page = context.new_page()
        while True:
            try:
                page.goto(SITE + "/intro", wait_until="domcontentloaded", timeout=60000)
                break
            except PageTimeout as exc:
                report_timeout(first, "로그인 페이지 접속", exc)
                if input("Enter 재접속 / Q 종료: ").strip().lower() == "q":
                    return
        print("브라우저 하단에 초록색 준비 완료 안내가 뜬 뒤 엑셀을 클릭하세요.", flush=True)
        skipped = 0
        reuse = None
        while True:
            try:
                page = first_table(context, first, members[first], skipped + 1 < len(todo), reuse)
                reuse = None
            except NoFinancialData as exc:
                report_timeout(first, members[first], exc)
                todo.pop(0)
                if not todo:
                    print("남은 대상이 없습니다. 자료가 없는 종목은 미저장 상태입니다.")
                    return
                first = todo[0]
                reuse = exc.page
                time.sleep(3)
                continue
            if page is None:
                todo.append(todo.pop(0))
                skipped += 1
                first = todo[0]
                print("보류한 종목은 자동 반복 때 마지막에 다시 시도합니다.")
                continue
            path = urlsplit(page.url).path
            try:
                first_download(page, first, members[first], folders[first] / f"{first}.xlsx")
                break
            except PageTimeout as exc:
                report_timeout(first, "첫 엑셀 다운로드", exc)
        if len(todo) == 1:
            return
        pick = page.evaluate("window.__epicPick")
        if not pick or path.endswith("/dashboard") or urlsplit(page.url).path != path:
            raise ValueError("FS Core 전용 주소나 버튼을 확인하지 못해 자동 반복을 중지합니다.")
        if input(f"첫 파일과 자동 다운로드 이용 조건을 확인했다면 나머지 {len(todo)-1}개 진행을 위해 YES 입력: ").strip().upper() != "YES":
            return
        if args.after_pid:
            wait_for_previous(args.after_pid, page)
        failed = []
        consecutive = 0
        for i, code in enumerate(todo[1:], start=2):
            print(f"[{i}/{len(todo)}]", code, members[code], flush=True)
            dest = folders[code] / f"{code}.xlsx"
            if dest.exists():
                continue
            time.sleep(3)
            try:
                repeat(page, path.replace(first, code, 1), code, members[code], pick, dest)
                consecutive = 0
            except NoFinancialData as exc:
                failed.append(code)
                report_timeout(code, members[code], exc)
                consecutive = 0
            except PageTimeout as exc:
                if not args.market or not company_path(page, code):
                    raise
                failed.append(code)
                consecutive += 1
                report_timeout(code, "자동 다운로드 보류", exc)
                if consecutive >= 3:
                    if input("3개사 연속 시간 초과. 현재 표와 로그인 상태를 확인한 뒤 Enter로 다음 종목 진행 / Q 종료: ").strip().lower() == "q":
                        return
                    consecutive = 0
        print(f"대상 중 미저장 {len(failed)}개사", *failed)


if __name__ == "__main__":
    try:
        main()
    except (Error, ValueError, BadZipFile, OSError) as exc:
        raise SystemExit(f"중지됨. 기존 저장 파일은 유지됩니다. {str(exc).splitlines()[0]}")
