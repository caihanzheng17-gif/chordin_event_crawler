"""M7 收尾批次 Work Line B — 重庆市文旅委 官方演出审批 Discovery 候选解析.

Offline tests over REAL captured pages (fixtures/cq_whly_approval/), covering:
paginated index parsing, （演出）批次过滤（演出机构/网文/艺术品排除）、批次表格逐行解析、
日期区间/单日之诚实保留（**绝不造钟点**）、独立增量（国泰两场交响）识别、缺失字段诚实、
以及候选记录语义（**绝不产 Event / 绝不进推荐**）。

Acceptance-critical guarantees:
  * ApprovalCandidate 是候选/早期线索记录，**绝不是 pipeline Event**，绝不建 Event、
    绝不进 recommendation。
  * 演出时间字段仅为**日期区间/单日**（页面无开演钟点）→ 绝不猜钟点、绝不造 start_time。
  * 任何字段仅当真实页面标签/表格单元格提供时才设置；URL 不猜测。
  * maybe_classical 只是信息性 triage 提示，绝不是 music_scope，绝不喂推荐逻辑。
  * 城市归属极简：审批源不产 Event，无城市门问题；仅按表中「演出地址」保留原样。
"""
import dataclasses
import os
import re
import subprocess
import sys

import pytest

_FIX = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures",
                    "cq_whly_approval")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

from chordins_core.sources import cq_whly_approval as cq  # noqa: E402


def _read(name):
    with open(os.path.join(_FIX, name), encoding="utf-8") as fh:
        return fh.read()


INDEX = lambda: _read("index.html")
BATCH_1208 = lambda: _read("post_t20261208_16548129.html")
BATCH_1124 = lambda: _read("post_t20261201_16509588.html")

BATCH_1208_URL = ("https://whlyw.cq.gov.cn/zwgk_221/fdzdgknr/xzxk/xzxkjg/"
                  "whxzxkjg/202612/t20261208_16548129.html")


# ---------------------------------------------------------------------------
# Index / 分页
# ---------------------------------------------------------------------------

def test_index_parses_records_and_pagination():
    page = cq.parse_index(INDEX(), cq.INDEX_URL)
    assert len(page.entries) == 15
    assert page.total_records == 404
    assert page.total_pages == 27
    assert page.current_page == 1
    nxt = page.next_page_url(cq.INDEX_URL)
    assert nxt.endswith("whxzxkjg/index_2.html")


def test_index_flags_performance_batches_only():
    page = cq.parse_index(INDEX(), cq.INDEX_URL)
    perf = [e for e in page.entries if e.is_performance_batch]
    # 演出类批次（其余为演出机构/网文/艺术品）
    assert len(perf) == 5
    for e in perf:
        assert "（演出）" in e.title
    # 非演出批次不被误标
    others = [e for e in page.entries if not e.is_performance_batch]
    assert len(others) == 10
    assert all("（演出）" not in e.title for e in others)


def test_index_last_page_no_next():
    # index_26.html 实为最末页（createPage(27, 26) -> 第 27 页）——总 27 页，无下一页
    page = cq.parse_index(_read("index_26.html"), cq.INDEX_URL)
    assert page.total_pages == 27
    assert page.current_page == 27
    assert page.next_page_url(cq.INDEX_URL) is None


# ---------------------------------------------------------------------------
# 批次详情 / 表格逐行
# ---------------------------------------------------------------------------

def test_batch_parses_all_rows():
    cands = cq.parse_batch(BATCH_1208(), BATCH_1208_URL)
    assert len(cands) == 12
    # 字段按真实表格列
    first = cands[0]
    assert first.approval_id == "500000522026000424"
    assert first.project_name == "让快乐闪耀-跟随歌声探索中国.重庆站"
    assert first.organizer == "重庆北部文旅集团有限公司"
    assert first.venue_address
    assert first.authority == "市文化旅游委"
    assert first.approval_date == "2026-11-27"      # 斜杠 -> ISO


def test_show_time_is_date_range_only_no_clock():
    cands = cq.parse_batch(BATCH_1208(), BATCH_1208_URL)
    # 驻场演出跨月日期区间：绝不猜钟点、绝不造单场日期
    resident = next(c for c in cands if "音乐房子北滨路店" in (c.project_name or ""))
    assert resident.show_date_range is not None
    assert "2026/12/10" in resident.show_date_range and "2027/02/15" in resident.show_date_range
    # 单日场次保留单日：2027动力火车 3/20
    single = next(c for c in cands if "动力火车" in (c.project_name or ""))
    assert single.show_date_range == "2027/3/20"
    # 没有任何字段是 start_time / 钟点——解析模型根本没有钟点字段
    assert not any(f.name in ("start_time", "event_date", "local_show_date")
                   for f in dataclasses.fields(cq.ApprovalCandidate))
    assert not any(re.search(r"\d{1,2}[:：]\d{2}", c.show_date_range or "")
                   for c in cands)


def test_guotai_symphony_deltas_detected():
    """独立于 cqdjy（仅重庆大剧院）的国泰艺术中心两场交响候选。"""
    cands = cq.parse_batch(BATCH_1208(), BATCH_1208_URL)
    gts = [c for c in cands
           if (c.venue_address or "") and "国泰" in c.venue_address and c.maybe_classical]
    names = {(c.project_name, c.show_date_range) for c in gts}
    assert ("德国杜塞尔多夫青年交响乐团新年音乐会", "2027/1/2") in names
    assert ("维也纳之声2027新年音乐会", "2027/1/8") in names
    # maybe_classical 仅为线索提示，绝不等于 music_scope
    for c in gts:
        assert getattr(c, "music_scope", None) is None


def test_maybe_classical_never_an_authoritative_scope():
    cands = cq.parse_batch(BATCH_1208(), BATCH_1208_URL)
    cls = [c for c in cands if c.maybe_classical]
    assert len(cls) >= 4
    # ApprovalCandidate 没有任何 music_scope 字段（不是推荐用）
    assert not hasattr(cands[0], "music_scope")


def test_batch_is_not_event():
    """核心契约：审批候选绝不产出 pipeline Event。"""
    assert not hasattr(cq.ApprovalCandidate, "build_event")
    # 模块不导出任何 build_event / build_all（与 gd_whly_approval 同层的证据）
    assert not hasattr(cq, "build_event")
    assert not hasattr(cq, "build_all")


# ---------------------------------------------------------------------------
# Runner（隔离，不落正式数据/不触指针）
# ---------------------------------------------------------------------------

def test_runner_isolated(tmp_path):
    audit = tmp_path / "out"
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "run_cq_whly_approval.py"),
         "--out", str(audit)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "MODE=OFFLINE" in r.stdout
    assert "CANDIDATES=22" in r.stdout     # 2 个演出批次（12-08: 12 + 11-24: 10）
    assert "GTSY" in r.stdout              # 国泰两场交响独立增量醒目
    assert audit.joinpath("cq_whly_approval_candidates.ndjson").exists()
    assert audit.joinpath("cq_whly_approval_candidates.csv").exists()
    assert "M4_S3_CURRENT" not in r.stdout  # 未触指针
    assert "DELIVERY" not in r.stdout        # 未发布


def test_runner_honestly_reports_missing_fixture_batches():
    """索引列出的演出批次若无详情 fixture -> runner 如实报 FAIL，绝不伪造候选。"""
    import tempfile as _tf
    import pathlib as _pl
    outdir = _pl.Path(_tf.mkdtemp(prefix="cq-whly-test-"))
    r = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts", "run_cq_whly_approval.py"),
         "--out", str(outdir)],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0
    assert "FAIL" in r.stdout            # 如实标注缺 fixture 的批次
    assert r.stdout.count("batch fetch returned empty") >= 1
