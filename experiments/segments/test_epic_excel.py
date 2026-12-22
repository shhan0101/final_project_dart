import base64
from io import BytesIO
from pathlib import Path

import pytest
from openpyxl import Workbook
from playwright.sync_api import Route, sync_playwright

from epic_excel import SITE, PICK, check_page, companies, first_download, first_table, repeat, save_file


def test_kospi_resume(tmp_path, monkeypatch, capsys):
    import epic_excel as epic
    row = "<tr><td>삼성에피스홀딩스</td><td> 유가 </td><td>0126Z0</td></tr>"
    members = epic.parse_market(row + "<tr><td>동화약품</td><td>유가</td><td>000020</td></tr>", "유가")
    with pytest.raises(ValueError):
        epic.parse_market(row.replace("유가", "코스닥"), "유가")
    monkeypatch.setattr(epic, "market_companies", lambda key: members)
    monkeypatch.setattr(epic, "OUT", tmp_path)
    monkeypatch.setattr("sys.argv", ["epic_excel.py", "--kospi", "--plan"])
    (tmp_path / "0126Z0.xlsx").touch()
    (tmp_path / "000020.partial.xlsx").touch()
    epic.main()
    assert capsys.readouterr().out.splitlines()[1:] == ["000020 동화약품"]
    (tmp_path / "000020.xlsx").touch()
    epic.main()
    assert "받을 기업 0개사" in capsys.readouterr().out


def test_kosdaq_resume(tmp_path, monkeypatch, capsys):
    import epic_excel as epic
    members = epic.parse_market("<tr><td>덕양에너젠</td><td>코스닥</td><td>0001A0</td></tr>", "코스닥")
    monkeypatch.setattr(epic, "market_companies", lambda key: {"kosdaq": members}[key])
    monkeypatch.setattr(epic, "OUT", tmp_path / "epic_excel")
    monkeypatch.setattr("sys.argv", ["epic_excel.py", "--kosdaq", "--plan"])
    epic.main()
    assert "0001A0 덕양에너젠" in capsys.readouterr().out
    out = tmp_path / "epic_excel_kosdaq"
    out.mkdir()
    (out / "0001A0.xlsx").touch()
    epic.main()
    assert "받을 기업 0개사" in capsys.readouterr().out


def test_detect_first_tab(monkeypatch: pytest.MonkeyPatch) -> None:
    def mock(route: Route) -> None:
        route.fulfill(content_type="text/html; charset=utf-8", body="""
          <div>하이트진로</div><a href="/company/A000080/fs-core">FS Core</a>
          <p>매출액</p>""")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context()
        context.route("**/*", mock)
        original = context.new_page()
        original.goto(SITE + "/intro")
        monkeypatch.setattr("builtins.input", lambda _: "")
        auto = first_table(context, "000080", "하이트진로")
        assert auto.url.endswith("/A000080/fs-core")
        auto.close()
        other = context.new_page()
        other.goto(SITE + "/company/A011230/fs-core")
        other.set_content("<div>삼화전자</div><div>FS Core</div><p>매출액</p>")
        check_page(other, "011230", "삼화전자공업")
        other.goto(SITE + "/company/A088980/fsCore")
        other.set_content("<div>맥쿼리인프라</div><div>FS Core</div><table><tr><td>운용수익</td></tr></table>")
        check_page(other, "088980", "맥쿼리인프라")
        other.set_content("<div>맥쿼리인프라</div><div>FS Core</div><p>데이터가 없습니다</p>")
        import epic_excel as epic
        with monkeypatch.context() as patch:
            wait = epic.wait_visible
            patch.setattr(epic, "wait_visible", lambda loc, desc, ms: wait(loc, desc, 500))
            with pytest.raises(epic.PageTimeout, match="표 셀 0개.*자료 없음 안내 감지"):
                check_page(other, "088980", "맥쿼리인프라")
        other.goto(SITE + "/company/A0030R0/fsCore")
        other.set_content("<h1>대신밸류리츠</h1><div>FS Core</div><p>관련 데이터가 없습니다</p>")
        with pytest.raises(epic.NoFinancialData) as missing:
            first_table(context, "0030R0", "대신밸류리츠")
        with monkeypatch.context() as patch:
            patch.setattr("builtins.input", lambda _: pytest.fail("불필요한 입력 대기"))
            assert first_table(context, "000080", "하이트진로", reuse=missing.value.page) == other
        other.goto(SITE + "/company/A0030R0/fsCore")
        other.set_content("<h1>대신밸류리츠</h1><div>FS Core</div><p>관련 데이터가 없습니다</p>")
        other.evaluate("() => setTimeout(() => document.querySelector('p').textContent='임대수익', 250)")
        check_page(other, "0030R0", "대신밸류리츠")
        other.goto(SITE + "/company/000080/fsCore?tab=table")
        wrong = context.new_page()
        wrong.goto(SITE + "/company/A005930/fs-core")
        assert first_table(context, "000080", "하이트진로") == other
        browser.close()


def test_retry_dashboard(tmp_path, monkeypatch):
    from playwright.sync_api import Locator, TimeoutError as PageTimeout
    monkeypatch.setattr("epic_excel.OUT", tmp_path / "epic_excel")
    click = Locator.click
    attempts = []

    def slow_click(locator, **kwargs):
        attempts.append(kwargs["timeout"])
        if len(attempts) == 1:
            raise PageTimeout("slow menu")
        return click(locator, **kwargs)

    monkeypatch.setattr(Locator, "click", slow_click)
    answers = iter(["s", "", ""])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        context = browser.new_context()
        context.route("**/*", lambda route: route.fulfill(
            content_type="text/html; charset=utf-8",
            body='<a href="/company/A261780/fsCore">FS Core</a><h1>아리바이오랩</h1><p>A261780 매출액</p>'))
        context.new_page()
        assert first_table(context, "088980", "맥쿼리인프라", True) is None
        assert first_table(context, "261780", "아리바이오LAB").url.endswith("/fsCore")
        assert attempts == [30000, 30000]
        assert "261780 FS Core 메뉴 클릭" in (tmp_path / "epic_timeouts.log").read_text(encoding="utf8")
        browser.close()


def test_mock_export(tmp_path: Path, monkeypatch) -> None:
    assert companies()["005930"] == "삼성전자"
    def mock(route: Route) -> None:
        name = "삼성전자" if "005930" in route.request.url else "SK하이닉스"
        book = Workbook()
        book.active.append([name, "매출액", 100])
        stream = BytesIO()
        book.save(stream)
        payload = base64.b64encode(stream.getvalue()).decode()
        route.fulfill(content_type="text/html; charset=utf-8", body=f"""
            <div>{name}</div><div>FS Core</div><p>매출액</p>
            <button onclick="downloadFile()">엑셀</button>
            <script>function downloadFile(){{
              let link=document.createElement('a');
              link.download='test.xlsx';
              link.href='data:application/octet-stream;base64,{payload}';
              link.click();
            }}</script>""")
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="msedge", headless=True)
        page = b.new_page()
        page.route("**/*", mock)
        page.goto(SITE + "/company/A005930/mock")
        page.evaluate("""() => {
            const observer = new MutationObserver(() => {
                if (document.querySelector('[data-epic-ready]')) {
                    observer.disconnect();
                    document.querySelector('button').click();
                }
            });
            observer.observe(document.body, {childList:true});
        }""")
        first_download(page, "005930", "삼성전자", tmp_path / "005930.xlsx")
        assert not page.locator("[data-epic-ready]").count()
        assert (tmp_path / "005930.xlsx").exists()
        check_page(page, "005930", "삼성전자")
        monkeypatch.setattr("epic_excel.display_names", lambda: {("005930", "법인명"): "삼성전자"})
        check_page(page, "005930", "법인명")
        with pytest.raises(ValueError, match="종목 주소"):
            check_page(page, "000660", "법인명")
        page.evaluate(PICK)
        with page.expect_download() as item:
            page.locator("button").click()
        with pytest.raises(ValueError, match="동일"):
            save_file(item.value, tmp_path / "000002.xlsx")
        pick = page.evaluate("window.__epicPick")
        args = (page, "/company/A000660/mock", "000660", "SK하이닉스")
        repeat(*args, pick, tmp_path / "000660.xlsx")
        assert len(list(tmp_path.glob("*.xlsx"))) == 2
        with pytest.raises(ValueError, match="버튼"):
            repeat(*args, [pick[0], "changed"], tmp_path / "000003.xlsx")
        b.close()
