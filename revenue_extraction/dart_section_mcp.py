"""Read-only MCP stdio server bound to one hash-pinned DART filing."""
import argparse
from functools import cached_property
from hashlib import sha256
from html import unescape
import re

from pipeline_paths import DART_XML

TOOL = "get_business_sections_34"
DESCRIPTION = "3절 원재료 및 생산설비와 4절 매출 및 수주상황의 본문을 한 번에 조회한다."
SECTIONS = ((3, "원재료및생산설비"), (4, "매출및수주상황"))
TITLE = re.compile(r"<TITLE\b[^>]*>(.*?)</TITLE>", re.S)


def clean(text):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", text)).split())


def section_text(xml, number, title):
    # Only the numbered subsection of II. Do not match similarly named appendices.
    chapter = next((m for m in TITLE.finditer(xml)
                    if re.fullmatch(r"(?:II|Ⅱ)\.사업의내용", clean(m[1]).replace(" ", ""))), None)
    if not chapter:
        return None
    end = xml.find("</SECTION-1>", chapter.end())
    if end < 0:
        return None
    for m in TITLE.finditer(xml, chapter.end(), end):
        if clean(m[1]).replace(" ", "") != f"{number}.{title}":
            continue
        stop = xml.find("</SECTION-2>", m.end(), end)
        if stop < 0:
            return None
        body = xml[m.end():stop]
        if re.search(r"<SECTION-2\b", body):
            return None
        # Preserve table row and cell boundaries for the model.
        body = re.sub(r"</(?:TD|TH|TE)>", " | ", body)
        return "\n".join(filter(None, map(clean, re.split(r"</(?:P|TR|TITLE)>", body))))
    return None


class Filing:
    def __init__(self, code, receipt, digest):
        if not (re.fullmatch(r"[0-9A-Z]{6}", code) and re.fullmatch(r"[0-9]{14}", receipt)
                and re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("Invalid DART identity")
        self.code, self.receipt, self.digest = code, receipt, digest

    @cached_property
    def xml(self):
        path = (DART_XML / self.code / (self.receipt + ".xml")).resolve()
        if not path.is_relative_to(DART_XML.resolve()):
            raise ValueError("Outside DART main")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != self.digest:
            # Same line-ending convention as detail_pilot.original_bytes.
            raw = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n", 3)
        if sha256(raw).hexdigest() != self.digest:
            raise ValueError("DART filing hash mismatch")
        return raw.decode("utf-8-sig")

    def bundle(self):
        sections = []
        for number, title in SECTIONS:
            text = section_text(self.xml, number, title)
            sections.append(dict(section=number, title=title,
                                 status="ok" if text else "missing", text=text or ""))
        return dict(code=self.code, receipt=self.receipt, filing_sha=self.digest, sections=sections)


def server(filing):
    from mcp.server.fastmcp import FastMCP
    from mcp.types import ToolAnnotations

    app = FastMCP("DART business sections", log_level="WARNING")
    readonly = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)

    @app.tool(name=TOOL, description=DESCRIPTION, annotations=readonly)
    def get_sections() -> dict[str, str | list[dict[str, str | int]]]:
        return filing.bundle()

    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("code")
    parser.add_argument("receipt")
    parser.add_argument("filing_sha")
    args = parser.parse_args()
    server(Filing(args.code, args.receipt, args.filing_sha)).run(transport="stdio")
