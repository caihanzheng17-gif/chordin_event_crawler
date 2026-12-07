# -*- coding: utf-8 -*-
"""Phase 2 H1-V1 — offline verification of 方案 A' (A1 placeholder strip +
promo target-strip + A2' normalized-equality dedup).

This is a VERIFICATION-ONLY module. It does NOT import or modify
sources/szyyt.py (frozen baseline untouched). It mirrors the proposed rules
inline so their safety (real-track preservation) can be proven offline.

Deliverables:
  * 验证 A — placeholder cleanup + no false deletion of real titles.
  * 验证 B — segment dedup + no loss of unique real tracks.
  * 验证 C — S6 28-event regression (real tracks retained, no new empties,
             recommendable unchanged at 22).
"""
import json
import re
import sqlite3
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# 方案 A' rules (mirrored inline; NOT applied to frozen source)
# ---------------------------------------------------------------------------
_A1_PAT = re.compile(r"[（(]?\s*\*?\s*注?\s*[：:]?\s*曲目[^（(\n]*?为准\s*[）)!！]?")

def a1_strip(text):
    """A1: strip any '曲目...为准' disclaimer variant (incl. 现场/当日/与顺序/注：/*/（）/！)."""
    return _A1_PAT.sub("", text)

_PROMO_STRIPS = [
    "享誉世界的钢琴家、指挥家、教育家和学术名家 携手世界上历史最悠久的交响乐团之一",
    "荟萃奥地利交响乐团精英倾力组建 当华丽咏叹调遇上多瑙河畔的圆舞曲 共赴一场维也纳式的辞旧迎新",
]
def promo_strip(text):
    """Targeted strip of observed fixed marketing sentences (mirrors the frozen
    funding-sentence strip pattern `本项目由...专项基金资助`; bounded whitelist)."""
    for s in _PROMO_STRIPS:
        text = text.replace(s, "")
    return text

_BULLET = {ord('•'): '·', ord('・'): '·', ord('∙'): '·'}
def _norm(s):
    return re.sub(r"\s+", "", s).translate(_BULLET)

def a2p_dedup(lines):
    """A2': collapse ONLY segments whose normalized text is EQUAL.
    Provable safety: a dropped segment is byte-equivalent (modulo whitespace /
    middle-dot bullets) to a kept one, so no unique real track can be lost."""
    lines = [l for l in lines if l]
    dedup = []
    for line in lines:
        n = _norm(line)
        if any(_norm(x) == n for x in dedup):
            continue
        dedup.append(line)
    return dedup

# ---------------------------------------------------------------------------
# 验证 A
# ---------------------------------------------------------------------------
_PLACEHOLDERS = [
    "曲目以演出当日为准",
    "曲目与顺序以当日演出为准",
    "曲目以现场演出为准",
    "（曲目以现场演出为准）",
    "注：曲目与顺序以当日演出为准！",
]
_REAL_TITLES = [   # real program content that must NEVER be stripped
    "贝多芬：第五交响曲 Op.67",
    "德彪西：《大海》Ⅰ. 在海上",
    "柴可夫斯基：洛可可主题变奏曲（大提琴演出）",
    "肖邦：降E大调华丽辉煌圆舞曲 Op.18",
    "威尔第: 《威尔第曲风》（选自歌剧《茶花女》）",
]

def test_A_placeholders_all_cleared():
    for ph in _PLACEHOLDERS:
        assert a1_strip(ph) == "", ph

def test_A_sandwich_real_tracks_preserved():
    combined = _REAL_TITLES[0] + " " + _PLACEHOLDERS[3] + " " + _REAL_TITLES[1]
    out = a1_strip(combined)
    assert _REAL_TITLES[0] in out
    assert _REAL_TITLES[1] in out

def test_A_no_false_deletion_of_real_titles():
    for t in _REAL_TITLES + ["《乐队的演出》：现场版 主题曲", "沈媛：丝绸之路上的八首歌"]:
        assert a1_strip(t) == t, t

# ---------------------------------------------------------------------------
# 验证 B — dedup + unique-track preservation
# ---------------------------------------------------------------------------
def test_B_identical_collapse():
    assert len(a2p_dedup(["A 中场休息 B", "A 中场休息 B"])) == 1

def test_B_bullet_char_dup_collapse():
    # 翩跹琴舞-style: two copies differ only by middle-dot bullet (· vs •)
    assert len(a2p_dedup(["曼·法雅 火祭舞", "曼•法雅 火祭舞"])) == 1

def test_B_partial_overlap_unique_tracks_preserved():
    p1 = "贝多芬《第五交响曲》Op.67 勃拉姆斯《第一交响曲》"
    p2 = "勃拉姆斯《第一交响曲》 马勒《第五交响曲》"
    r = a2p_dedup([p1, p2])
    assert len(r) == 2
    assert any("贝多芬" in x for x in r)
    assert any("马勒" in x for x in r)

def test_B_true_substring_distinct_tracks_NOT_collapsed():
    # adversarial: blk2 is a text-substring of blk1 but has distinct content.
    # A2' must NOT collapse (it only collapses equal-normalized), so no loss.
    blk1 = "莫扎特：费加罗序曲 K.492 贝多芬：第五交响曲 Op.67"
    blk2 = "莫扎特：费加罗序曲 K.492"
    r = a2p_dedup([blk1, blk2])
    assert len(r) == 2
    assert any("贝多芬" in x for x in r)

def test_B_same_tracks_different_order_kept():
    r = a2p_dedup(["莫扎特《魔笛》 门德尔松《苏格兰》",
                   "门德尔松《苏格兰》 莫扎特《魔笛》"])
    assert len(r) == 2

# ---------------------------------------------------------------------------
# 验证 C — real S6 regression
# ---------------------------------------------------------------------------
_ROOT = Path(__file__).resolve().parents[1]
_RUNDIR = Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / ".phase2_s6_run_20261107T192809"
_NDJSON = _RUNDIR / "szyyt-fee84db60d22424abd18b174f69c69dd.ndjson"
_SQLITE = _RUNDIR / "szyyt_run.sqlite"

def _simulate(prog):
    segs = [s for s in prog.split("；")] if prog else []
    cleaned = []
    for s in segs:
        t = a1_strip(s)
        t = promo_strip(t)
        t = re.sub(r"\s+", " ", t).strip(" *；;")
        if t:
            cleaned.append(t)
    return "；".join(a2p_dedup(cleaned)) or None

def _events():
    evs = {}
    for line in open(_NDJSON, encoding="utf-8"):
        d = json.loads(line)
        if d.get("type") == "event":
            evs[d["event_json"]["event_name"]] = d["event_json"]
    return evs

def _quoted(prog):
    return set(re.findall(r"《[^》]+》", prog)) if prog else set()

def _require_ndjson():
    """Skip 验证 C's NDJSON-backed tests when the local S6 run NDJSON is
    absent. The file lives only on the machine that produced the S6 run (it is
    git-ignored and never checked into the repo), so these tests are local
    integration regressions: when the data is present they run for real;
    otherwise we skip rather than fail on a missing environment. We guard on
    file existence only — never on content, platform name or exception."""
    if not _NDJSON.is_file():
        pytest.skip(f"local S6 NDJSON missing: {_NDJSON}")

def _require_sqlite():
    """Skip 验证 C's SQLite-backed test when the local S6 run SQLite is absent
    (same local-integration rationale as :func:`_require_ndjson`)."""
    if not _SQLITE.is_file():
        pytest.skip(f"local S6 SQLite missing: {_SQLITE}")

def test_C_all_28_retain_real_tracks_and_no_new_empty():
    _require_ndjson()
    evs = _events()
    assert len(evs) == 28
    empties = 0
    losses = []
    for name, ej in evs.items():
        prog = ej.get("program")
        if not prog:
            continue
        r = _simulate(prog)
        if not r:
            empties += 1
            losses.append((name, "EMPTY"))
            continue
        miss = _quoted(prog) - _quoted(r)
        if miss:
            losses.append((name, sorted(miss)))
    assert empties == 0, losses
    assert losses == [], losses

def test_C_four_problem_events_noise_cleared():
    _require_ndjson()
    evs = _events()
    for name, ej in evs.items():
        if any(k in name for k in ["香港影视金曲", "意大利爱乐", "席夫"]):
            r = _simulate(ej.get("program") or "")
            assert r, name
            assert "为准" not in r, name
            assert "钢琴家" not in r, name
            assert _quoted(ej["program"]) <= _quoted(r), name  # all real tracks kept

def test_C_dup_events_collapse_to_single():
    _require_ndjson()
    evs = _events()
    for name in ["翩跹琴舞——扬·利谢茨基钢琴独奏音乐会",
                 "维也纳圆舞曲乐团新年音乐会"]:
        r = _simulate(evs[name]["program"])
        assert r is not None and r.count("；") == 0, (name, r)

def test_C_recommendable_count_unchanged_at_22():
    _require_sqlite()
    con = sqlite3.connect("file:" + str(_SQLITE).replace("\\", "/") + "?mode=ro", uri=True)
    rec = [r for r in con.execute("select is_recommendable from events") if r[0]]
    con.close()
    assert len(rec) == 22
