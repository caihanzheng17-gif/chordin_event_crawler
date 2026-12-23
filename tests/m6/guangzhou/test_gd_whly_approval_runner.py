"""Task D-Fix — runner scan-limit vs. real-failure semantics.

Verifies that reaching ``--max-pages`` (a deliberate constrained/partial scan)
is expressed as a normal *limited* scan and is NOT counted as a FAILURE, while
real network / detail-fetch / detail-parse failures are still reported honestly.
Uses controlled injectable fetchers — no network, no fixture-masquerading.

Four acceptance cases from Task D-Fix §一:
  1. single page (no next) + max_pages=1 -> complete scan, FAILURES=0.
  2. a real next page exists but the cap is reached -> scan=limited, FAILURES=0,
     never reported as a collection failure.
  3. a real network/request failure -> still reported as a FAILURE.
  4. a detail-parse / detail-fetch failure -> reported per the error contract,
     never faked as success.
"""
import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.dirname(_ROOT))

_FIX = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures", "gd_whly_approval")

from scripts.m6.guangzhou import run_gd_whly_approval as runner  # noqa: E402
from chordins_core.sources import gd_whly_approval as gd  # noqa: E402


def _index(list_items: str, with_next: bool = True, page: int = 1,
           base="https://whly.gd.gov.cn/audit_newspjggg/index.html") -> str:
    next_anchor = (f'<a class="next" href="{base.replace("index.html", "index_2.html")}">下一页</a>'
                   if with_next else "")
    return f"""
<html><head><title>审批结果公告_广东省文化和旅游厅</title></head><body>
<div class="page_div"><div class="page">
  <a class="current" href="{base}">{page}</a>
  {next_anchor}
</div></div>
<ul>{list_items}</ul>
</body></html>"""


def _perf_item(post_id: str, name: str) -> str:
    url = f"https://whly.gd.gov.cn/audit_newspjggg/content/post_{post_id}.html"
    return (f'<li class="clearfix"><a href="{url}">'
            f'广东省营业性演出准予许可决定（{name}）</a>'
            f'<span class="list_time">2026年11月19日</span></li>')


def _rakhlin_detail() -> str:
    with open(os.path.join(_FIX, "detail_rakhlin.html"), encoding="utf-8") as fh:
        return fh.read()


# --- case 1: single page, no next, max_pages=1 -> complete, FAILURES=0 ------

def test_single_page_max_pages1_clean_termination():
    idx = _index(_perf_item("4979515", "拉赫林的疯狂一日"), with_next=False)
    seen = {"called": 0}

    def index_fetch(url):
        seen["called"] += 1
        return idx

    def detail_fetch(url):
        return _rakhlin_detail()

    candidates, failures, scan = runner._collect_candidates(
        index_fetch, detail_fetch, max_pages=1)
    assert scan == "complete"
    assert failures == []
    assert len(candidates) == 1
    assert seen["called"] == 1
    assert candidates[0].approval_id == "440303110009"


# --- case 2: real next page exists + max_pages=1 -> limited, FAILURES=0 ------

def test_next_page_exists_but_cap_reached_is_limited_not_failure():
    idx = _index(_perf_item("4979515", "拉赫林的疯狂一日"), with_next=True)
    calls = {"n": 0}

    def index_fetch(url):
        calls["n"] += 1
        return idx

    def detail_fetch(url):
        return _rakhlin_detail()

    candidates, failures, scan = runner._collect_candidates(
        index_fetch, detail_fetch, max_pages=1)
    assert scan == "limited"          # constrained/partial, NOT a failure
    assert failures == []             # cap exit never enters failures
    assert calls["n"] == 1            # page 2 not fetched (cap respected)


# --- case 3: real network failure still a FAILURE ----------------------------

def test_real_network_failure_is_reported():
    idx = _index(_perf_item("4979515", "拉赫林的疯狂一日"), with_next=True)

    def index_fetch(url):
        if url.endswith("index.html"):
            return idx
        raise ConnectionError("HTTP 503 from index_2.html")  # real request failure

    def detail_fetch(url):
        return _rakhlin_detail()

    candidates, failures, scan = runner._collect_candidates(
        index_fetch, detail_fetch, max_pages=3)  # cap high enough to hit the failure
    assert failures                        # the real network error is still reported
    assert any("index fetch" in why for _, why in failures)
    assert any("HTTP 503" in why for _, why in failures)
    assert candidates                       # page-1 candidate still collected
    # the failure aborts the scan (break on index error) -> not limited
    assert scan == "complete"


# --- case 4: detail parse / empty failure reported, never faked --------------

def test_detail_failure_is_reported_not_faked():
    idx = _index(_perf_item("4979515", "拉赫林的疯狂一日"), with_next=True)

    def index_fetch(url):
        return idx

    def detail_fetch(url):
        return ""                         # empty detail response -> real issue

    candidates, failures, scan = runner._collect_candidates(
        index_fetch, detail_fetch, max_pages=3)
    assert failures
    assert any("detail fetch returned empty" in why for _, why in failures)
    assert candidates == []               # no candidate fabricated from empty


def test_detail_parse_exception_is_reported():
    idx = _index(_perf_item("4979515", "拉赫林的疯狂一日"), with_next=True)

    def index_fetch(url):
        return idx

    def detail_fetch(url):
        raise ValueError("detail page malformed")  # structural anomaly

    candidates, failures, scan = runner._collect_candidates(
        index_fetch, detail_fetch, max_pages=3)
    assert failures
    assert any("detail fetch" in why for _, why in failures)
    assert any("malformed" in why for _, why in failures)
    assert candidates == []


# --- max_pages=None scans to exhaustion (no next) -> complete ---------------

def test_no_max_pages_scan_to_completion():
    idx = _index(_perf_item("4979515", "拉赫林的疯狂一日"), with_next=False)
    seen = {"n": 0}

    def index_fetch(url):
        seen["n"] += 1
        return idx

    def detail_fetch(url):
        return _rakhlin_detail()

    candidates, failures, scan = runner._collect_candidates(
        index_fetch, detail_fetch, max_pages=None)
    assert scan == "complete"
    assert failures == []
    assert seen["n"] == 1
