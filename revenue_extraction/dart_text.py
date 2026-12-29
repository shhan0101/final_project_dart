"""Text extraction from DART fragments, including literal angle-bracket labels."""
from html import unescape
import re


# DART also uses unescaped <당분기>, <전기말> and <product names> as text.
# Only strip structural markup. Decode entities after stripping, never before.
_ELEMENTS = """
DOCUMENT DOCUMENT-NAME FORMULA-VERSION COMPANY-NAME SUMMARY EXTRACTION BODY
COVER COVER-TITLE TITLE SUBTITLE LIBRARY SECTION SECTION-1 SECTION-2 SECTION-3
SECTION-4 SECTION-5 SECTION-6 TABLE-GROUP TABLE CAPTION COLGROUP COL THEAD
TBODY TFOOT TR TD TH TU TE P PGBRK IMAGE IMG IMG-CAPTION SPAN A BR DIV
SUP SUB STRONG FONT B I U EM UL OL LI
""".split()
_MARKUP = re.compile(
    r'<!--.*?-->|<\?.*?\?>|<!DOCTYPE\b[^>]*>|</?(?:'
    + '|'.join(map(re.escape, _ELEMENTS))
    + r')(?=[\s/>])(?:[^<>"\']|"[^"]*"|\'[^\']*\')*>',
    re.DOTALL | re.IGNORECASE,
)


def clean(text):
    return ' '.join(unescape(_MARKUP.sub(' ', text)).split())
