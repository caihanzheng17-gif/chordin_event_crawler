"""Read-only parser and small HTTP client for Guangzhou weekly performance permits.

Permit rows are source observations, never Events, ProjectLeads, or recommendation
inputs. In particular, ``许可对象`` and ``演出地址`` remain source-labelled values.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import time
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from typing import Optional
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

SOURCE_SLUG = "gz_mct_weekly_approval"
INDEX_URL = "http://wglj.gz.gov.cn/zwgk/xyxxsgs/xzxk/index.html"
PARSER_VERSION = "1.0.0"
USER_AGENT = "Chordins-M8-Guangzhou-Approval-Readonly/1.0 (+fixture/live opt-in)"
WEEKLY_TITLE_MARKER = "行政许可事项（营业性演出）"
EXPECTED_COLUMNS = ("序号", "许可日期", "许可编号", "许可对象", "业务类型", "许可事项", "演出地址", "演出时间")


class ParseError(ValueError):
    """The response does not have a recognizable Guangzhou page structure."""


@dataclass(frozen=True)
class WeeklyEntry:
    post_id: str
    title: str
    published_text: Optional[str]
    url: str


@dataclass(frozen=True)
class PermitRecord:
    source_slug: str
    weekly_post_id: str
    weekly_url: str
    row_number: int
    permit_no: str
    approval_date_raw: str
    permit_object_raw: str
    business_type_raw: str
    permit_item_raw: str
    performance_address_raw: str
    performance_dates_raw: str
    raw_cells: tuple[str, ...]
    parse_status: str = "parsed"
    duplicate_permit_in_week: bool = False

    @property
    def identity(self) -> tuple[str, str]:
        return self.source_slug, self.permit_no

    @property
    def content_sha256(self) -> str:
        payload = {
            "approval_date_raw": self.approval_date_raw,
            "permit_object_raw": self.permit_object_raw,
            "business_type_raw": self.business_type_raw,
            "permit_item_raw": self.permit_item_raw,
            "performance_address_raw": self.performance_address_raw,
            "performance_dates_raw": self.performance_dates_raw,
        }
        encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()

    def as_dict(self) -> dict:
        value = asdict(self)
        value["identity"] = list(self.identity)
        value["content_sha256"] = self.content_sha256
        return value


class _PageParser(HTMLParser):
    """Collect anchor text and table rows without third-party dependencies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: list[dict] = []
        self.tables: list[list[list[str]]] = []
        self._anchor: Optional[dict] = None
        self._table: Optional[list[list[str]]] = None
        self._row: Optional[list[str]] = None
        self._cell: Optional[list[str]] = None
        self._cell_tag: Optional[str] = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        attrs_d = dict(attrs)
        if tag == "a":
            self._anchor = {"href": attrs_d.get("href", ""), "title": attrs_d.get("title"), "text": []}
        elif tag == "table":
            self._table = []
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
            self._cell_tag = tag
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._anchor is not None:
            self._anchor["text"] = "".join(self._anchor["text"])
            self.anchors.append(self._anchor)
            self._anchor = None
        elif tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(_clean("".join(self._cell)))
            self._cell = None
            self._cell_tag = None
        elif tag == "tr" and self._row is not None and self._table is not None:
            self._table.append(self._row)
            self._row = None
        elif tag == "table" and self._table is not None:
            self.tables.append(self._table)
            self._table = None

    def handle_data(self, data: str) -> None:
        if self._anchor is not None:
            self._anchor["text"].append(data)
        if self._cell is not None:
            self._cell.append(data)


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(value or "")).strip()


def _page_parser(markup: str) -> _PageParser:
    if not markup or not markup.strip():
        raise ParseError("empty HTML response")
    parser = _PageParser()
    try:
        parser.feed(markup)
        parser.close()
    except Exception as exc:  # pragma: no cover - HTMLParser is tolerant, keep contract explicit
        raise ParseError(f"HTML parse error: {exc}") from exc
    return parser


def _post_id(url: str) -> Optional[str]:
    match = re.search(r"/content/post_(\d+)\.html(?:$|[?#])", url)
    return match.group(1) if match else None


def parse_index(markup: str, page_url: str) -> tuple[list[WeeklyEntry], list[str]]:
    """Return weekly approval links and literal pagination hrefs from an index."""
    parsed = _page_parser(markup)
    entries: list[WeeklyEntry] = []
    page_urls: list[str] = []
    for anchor in parsed.anchors:
        href = anchor["href"]
        if not href:
            continue
        absolute = urljoin(page_url, href)
        name = urlparse(absolute).path.rsplit("/", 1)[-1]
        if re.fullmatch(r"index(?:_\d+)?\.html", name):
            page_urls.append(absolute)
        pid = _post_id(absolute)
        title = _clean(anchor.get("title") or anchor.get("text") or "")
        if pid and WEEKLY_TITLE_MARKER in title:
            published = None
            # Published date is rendered in a sibling span, so do not infer it
            # from the weekly title; only the title and post link are required.
            entries.append(WeeklyEntry(pid, title, published, absolute))
    if not entries and not page_urls:
        raise ParseError("index structure not recognized: no post links or pagination links")
    unique_entries: dict[str, WeeklyEntry] = {entry.post_id: entry for entry in entries}
    unique_pages = list(dict.fromkeys(page_urls))
    return list(unique_entries.values()), unique_pages


def parse_weekly(markup: str, weekly_url: str) -> list[PermitRecord]:
    """Parse a weekly table. A recognized header with no body rows is valid empty."""
    parsed = _page_parser(markup)
    target_table: Optional[list[list[str]]] = None
    header_index = -1
    for table in parsed.tables:
        for index, row in enumerate(table):
            normalized = tuple(_clean(cell) for cell in row)
            if normalized == EXPECTED_COLUMNS:
                target_table, header_index = table, index
                break
        if target_table is not None:
            break
    if target_table is None:
        raise ParseError("weekly table structure not recognized: expected 8-column header missing")
    pid = _post_id(weekly_url)
    if pid is None:
        raise ParseError(f"weekly URL has no official post id: {weekly_url}")
    records: list[PermitRecord] = []
    for row_number, row in enumerate(target_table[header_index + 1 :], start=1):
        if len(row) == 1 and not row[0]:
            continue
        if len(row) != len(EXPECTED_COLUMNS):
            # Ignore title/footer rows, but a row with the serial-column shape
            # is a data row and must fail rather than silently lose a permit.
            if row and re.fullmatch(r"\d+", row[0]):
                raise ParseError(f"malformed data row {row_number}: expected 8 cells, got {len(row)}")
            continue
        cells = tuple(_clean(cell) for cell in row)
        if not cells[2]:
            if cells[0].isdigit():
                raise ParseError(f"data row {row_number} has no permit number")
            continue
        records.append(PermitRecord(
            source_slug=SOURCE_SLUG,
            weekly_post_id=pid,
            weekly_url=weekly_url,
            row_number=row_number,
            permit_no=cells[2],
            approval_date_raw=cells[1],
            permit_object_raw=cells[3],
            business_type_raw=cells[4],
            permit_item_raw=cells[5],
            performance_address_raw=cells[6],
            performance_dates_raw=cells[7],
            raw_cells=cells,
        ))
    counts: dict[str, int] = {}
    for record in records:
        counts[record.permit_no] = counts.get(record.permit_no, 0) + 1
    return [
        PermitRecord(**{**asdict(record), "duplicate_permit_in_week": counts[record.permit_no] > 1})
        for record in records
    ]


def fetch_html(url: str, timeout: float = 30.0) -> tuple[bytes, int, str, str]:
    """Perform one ordinary, unauthenticated GET. No retries or proxy handling."""
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.8"}, method="GET")
    try:
        with urlopen(request, timeout=timeout) as response:
            body = response.read()
            return body, int(response.status), response.headers.get("Content-Type", ""), response.geturl()
    except HTTPError as exc:
        body = exc.read()
        return body, int(exc.code), exc.headers.get("Content-Type", ""), exc.geturl()
    except (URLError, TimeoutError, OSError) as exc:
        raise RuntimeError(f"request failed: {type(exc).__name__}: {exc}") from exc


def content_digest(value: dict) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()
