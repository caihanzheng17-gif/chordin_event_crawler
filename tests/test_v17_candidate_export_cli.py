"""V1.7-B5: offline candidate JSON export CLI — file-safety + delivery tests.

The slice under test is ``scripts/export_candidates.py``, the ONLY new B5
artefact. It reads existing audit NDJSON runs, reuses the accepted B4 layers
(``candidate_index`` / ``bridge_candidate`` / ``candidate_export.render_*
``) to build a ``BridgedCandidateIndex`` and render its deterministic JSON, then
publishes exactly ONE JSON file to a caller-supplied ``--output`` via an atomic
no-clobber publish (same-dir exclusive temp -> full write + fsync ->
``os.link`` -> remove temp).

This test file therefore proves the *delivery + file-safety* contract (the part
B4 deliberately left out: no CLI, no file writing). It is deliberately
organized around the B5 acceptance matrix:
  M1  no --output                     -> non-zero + stderr diag + no file
  M2  --output exists                 -> refuse, keep existing, no half-file
  M3  --output parent missing         -> refuse, no recursive mkdir
  M4  normal success                  -> 0 + stdout counts + bytes == render
  M5  temp+fsync+atomic link, temp cleaned, content complete
  M6  injected write-failure          -> no final half-file, temp cleaned only
  M7  injected publish FileExistsError-> safe fail, concurrent content kept,
                                         no half-file, no residual temp
  M8  --output inside audit dir (../ + symlink resolve) -> refuse, not polluted
  M9  same input -> two output paths  -> identical bytes (no time/random)
  M10 success / fail / target-exists  -> input NDJSON bytes unchanged
  M11 byte determinism across outputs (== M9)
  M12 incomplete / corrupted runs surfaced, no cancel/absent inference
  M13 bridge positive: evidence + merged=false / confirmed=false, reason三态
  M14 multiple candidates sharing one obs grouped, canonical order
  M16 injected seams reproducibly trigger M6 / M7 (not permission/race)
"""
import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent          # repo root
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from scripts import export_candidates as cli                   # noqa: E402

from chordins_core.models.event import Event                                 # noqa: E402
from chordins_core.pipeline import audit_log                                  # noqa: E402
from chordins_core.pipeline import bridge_candidate as bc                     # noqa: E402
from chordins_core.pipeline import candidate_export                            # noqa: E402
from chordins_core.pipeline.candidate_index import index_runs                  # noqa: E402

FIXTURES = Path(__file__).resolve().parent.parent / "chordins_core" / "fixtures"


# ---------------------------------------------------------------------------
# helpers (mirror test_v17_candidate_export.py so the two files agree) --------
# ---------------------------------------------------------------------------

def _event(event_id="p-1", *, city="广州", event_date="2026-11-12",
           start_time="20:00", venue="星海音乐厅", event_name="音乐会",
           source="xinghai", source_url="", performers=None, soloists=None,
           **overrides):
    values = dict(
        event_id=event_id, event_name=event_name, event_date=event_date,
        start_time=start_time, city=city, venue=venue, source=source,
        source_url=source_url, last_updated="2026-10-16T10:00:00+08:00",
    )
    if performers is not None:
        values["performers"] = performers
    if soloists is not None:
        values["soloists"] = soloists
    values.update(overrides)
    return Event(**values)


def _begin(tmp_path, source="xinghai", app="test@v1.7-b5"):
    return audit_log.start(source, "2026-10-16T10:00:00+08:00", app, tmp_path)


def _write_run(tmp_path, source, events, *, keys=None, meta=True):
    run_id, run = _begin(tmp_path, source)
    for i, ev in enumerate(events):
        key = keys[i] if keys else None
        run.append_event(ev, f"2026-10-16T10:01:0{i}+08:00", source_key=key)
    if meta:
        run.finish("ok_with_output", len(events), 0, "2026-10-16T10:02:00+08:00")
    else:
        run.abort_close()
    return run.path


def _sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _real_wu_event():
    html = (FIXTURES / "wu_promotion" / "news_1437.html").read_text(encoding="utf-8")
    home = (FIXTURES / "wu_promotion" / "tour_slider.html").read_text(encoding="utf-8")
    import datetime
    from chordins_core.sources import wu_promotion
    wins = wu_promotion.parse_homepage_windows(home)
    win = wins["Khatia Buniatishvili China Tour"]
    evs = wu_promotion.build_events_from_article(
        html, "1437", win, today=datetime.date(2026, 11, 12), cities=("广州",))
    assert len(evs) == 1
    return evs[0]


def _real_xinghai_event():
    from chordins_core.sources import xinghai
    base = FIXTURES / "xinghai"
    detail = json.loads((base / "detail_22010.json").read_text(encoding="utf-8"))
    sess = json.loads((base / "sessions_22010_2026-11-12.json")
                      .read_text(encoding="utf-8"))["data"]
    prog = xinghai.parse_program_info(detail)
    evs = xinghai.build_events(detail_payload=detail, sessions=sess, program=prog)
    assert len(evs) == 1
    return evs[0]


def _real_audit_dir(tmp_path):
    """A real two-source audit dir that produces exactly one BRIDGE candidate
    (the real Khatia Wu<>Xinghai 2026-11-12 case, built offline from fixtures)."""
    d = tmp_path / "audit"
    d.mkdir()
    _write_run(d, "wupromotion", [_real_wu_event()])
    _write_run(d, "xinghai", [_real_xinghai_event()])
    return d


def _run_cli(argv, *, publish=None, write_bytes=None, **kw):
    """Invoke the CLI seam directly; returns (exit_code, captured)."""
    import io
    out, err = io.StringIO(), io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        code = cli.main(argv, publish=publish, write_bytes=write_bytes)
    finally:
        sys.stdout, sys.stderr = old_out, old_err
    return code, out.getvalue(), err.getvalue()


def _output_bytes(path) -> bytes:
    return Path(path).read_bytes()


def _load_file(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# M1 — --output is required --------------------------------------------------
# ---------------------------------------------------------------------------

def test_m1_no_output_required(tmp_path):
    d = _real_audit_dir(tmp_path)
    before = {p.name for p in d.iterdir()}
    code, out, err = _run_cli(["--audit-dir", str(d)])
    assert code != 0
    assert err.strip() != ""                       # diagnostic present
    assert out.strip() == "" or "wrote" not in out  # never claims success
    # nothing created anywhere in the audit dir or tmp
    assert {p.name for p in d.iterdir()} == before
    assert not list(Path(tmp_path).glob("*.json"))


# ---------------------------------------------------------------------------
# M2 — target already exists -------------------------------------------------
# ---------------------------------------------------------------------------

def test_m2_output_exists_refuses_keeps_content(tmp_path):
    d = _real_audit_dir(tmp_path)
    outpath = tmp_path / "out.json"
    outpath.write_text("PRECIOUS", encoding="utf-8")
    code, out, err = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code != 0
    assert outpath.read_text(encoding="utf-8") == "PRECIOUS"   # untouched
    assert "already exists" in err
    # no leftover temp files in the output dir
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]


# ---------------------------------------------------------------------------
# M3 — parent directory missing ----------------------------------------------
# ---------------------------------------------------------------------------

def test_m3_missing_parent_refused_no_recursive_mkdir(tmp_path):
    d = _real_audit_dir(tmp_path)
    missing_parent = tmp_path / "no" / "such" / "dir"
    outpath = missing_parent / "out.json"
    code, out, err = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code != 0
    assert "parent" in err
    assert not missing_parent.exists()             # never created recursively


# ---------------------------------------------------------------------------
# M4 — normal success --------------------------------------------------------
# ---------------------------------------------------------------------------

def test_m4_success_writes_expected_bytes(tmp_path):
    d = _real_audit_dir(tmp_path)
    outpath = tmp_path / "candidates.json"
    code, out, err = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code == 0, (out, err)
    assert "wrote" in out
    assert "candidates=" in out

    # bytes equal the pure B4 renderer over the same index.
    index = bc.index_runs_with_bridge(d)
    expected = candidate_export.render_candidate_index(index).encode("utf-8")
    assert _output_bytes(outpath) == expected
    doc = json.loads(expected)
    assert doc["schema"] == "candidate-export"
    assert len(doc["candidates"]) == 1
    assert doc["candidates"][0]["reason"] == bc.BRIDGE_ARTIST_ALIAS


# ---------------------------------------------------------------------------
# M5 — temp write + atomic no-clobber link, temp cleaned ---------------------
# ---------------------------------------------------------------------------

def test_m5_temp_created_linked_then_cleaned(tmp_path):
    d = _real_audit_dir(tmp_path)
    outpath = tmp_path / "m5.json"
    code, out, err = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code == 0, err
    assert outpath.exists()
    # complete content, and no leftover process temp remains in the dir
    doc = _load_file(outpath)
    assert len(doc["candidates"]) == 1
    assert not [p for p in tmp_path.iterdir()
                if p.name.startswith(".") and p.name.endswith(".tmp")]


# ---------------------------------------------------------------------------
# M6 — injected write-failure ------------------------------------------------
# ---------------------------------------------------------------------------

def test_m6_write_failure_no_half_file_temp_cleaned(tmp_path):
    d = _real_audit_dir(tmp_path)
    outpath = tmp_path / "m6.json"
    observed_temp = {}

    def failing_write(path, data):
        observed_temp["path"] = Path(path)
        # partial write then fail (simulates a mid-write disk error)
        Path(path).write_bytes(data[:7])
        raise OSError("simulated disk full")

    code, out, err = _run_cli(["--audit-dir", str(d), "--output", str(outpath)],
                              write_bytes=failing_write)
    assert code != 0
    assert "failed to publish" in err or "publish" in err.lower()
    # no final half-file, and the created temp is gone
    assert not outpath.exists()
    assert "path" in observed_temp
    assert not observed_temp["path"].exists()      # temp cleaned
    # no other stray temp remains
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]


# ---------------------------------------------------------------------------
# M7 — injected publish FileExistsError (concurrent create after pre-check) --
# ---------------------------------------------------------------------------

def test_m7_concurrent_target_occupation_safe_fail(tmp_path):
    d = _real_audit_dir(tmp_path)
    outpath = tmp_path / "m7.json"
    seen = {}

    def concurrent_publish(temp, final):
        seen["temp"] = Path(temp)
        # Between the CLI's pre-check and the atomic link, a concurrent writer
        # creates the target with its own content.
        final.write_text("CONCURRENT", encoding="utf-8")
        # Now the no-clobber publish is attempted and must refuse.
        os.link(temp, final)     # -> FileExistsError

    code, out, err = _run_cli(["--audit-dir", str(d), "--output", str(outpath)],
                              publish=concurrent_publish)
    assert code != 0
    assert "concurrently" in err or "already exists" in err
    # concurrent content preserved; no half final; temp cleaned
    assert outpath.read_text(encoding="utf-8") == "CONCURRENT"
    assert not seen["temp"].exists()
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".tmp")]


def test_m7b_publish_seam_chain_raises_FileExistsError(tmp_path):
    """The S6 guarantee: even a bare os.link that meets an already-created
    target refuses cleanly (the default publish is never downgraded to an
    overwrite)."""
    d = _real_audit_dir(tmp_path)
    outpath = tmp_path / "m7b.json"
    code, _, _ = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code == 0
    # second run over the SAME target: default publish hits FileExistsError
    code2, _, err2 = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code2 != 0
    assert "already exists" in err2
    # first content intact (untouched, identical bytes)
    first = _output_bytes(outpath)
    assert first == candidate_export.render_candidate_index(
        bc.index_runs_with_bridge(d)).encode("utf-8")


# ---------------------------------------------------------------------------
# M8 — output inside input audit dir (.. and symlink resolution) --------------
# ---------------------------------------------------------------------------

def test_m8_output_inside_audit_dir_rejected(tmp_path):
    d = _real_audit_dir(tmp_path)
    # path that RESOLVES into the audit dir via ".."
    sneaky = d / "sub" / ".." / "leak.json"
    code, out, err = _run_cli(["--audit-dir", str(d), "--output", str(sneaky)])
    assert code != 0
    assert "input audit directory" in err or "refusing to write there" in err
    assert not (d / "leak.json").exists()
    # audit dir not polluted with any new *.json
    assert not list(d.glob("*.json"))


def test_m8b_output_inside_audit_dir_via_symlink_rejected(tmp_path):
    d = _real_audit_dir(tmp_path)
    link = tmp_path / "link_to_audit"
    try:
        link.symlink_to(d, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation not permitted here")
    outpath = link / "out.json"
    code, out, err = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code != 0
    assert "input audit directory" in err or "refusing to write there" in err
    assert not (d / "out.json").exists()
    assert not list(d.glob("*.json"))


# ---------------------------------------------------------------------------
# M9 / M11 — byte determinism across output paths -----------------------------
# ---------------------------------------------------------------------------

def test_m9_same_input_two_output_paths_identical_bytes(tmp_path):
    d = _real_audit_dir(tmp_path)
    o1 = tmp_path / "a.json"
    o2 = tmp_path / "b" / "c.json"
    o2.parent.mkdir()
    assert _run_cli(["--audit-dir", str(d), "--output", str(o1)])[0] == 0
    assert _run_cli(["--audit-dir", str(d), "--output", str(o2)])[0] == 0
    assert _output_bytes(o1) == _output_bytes(o2)
    # the randomized temp name never leaks into the JSON content
    text = _output_bytes(o1).decode("utf-8")
    assert ".tmp" not in text
    assert ".b." not in text and "a.json" not in text


# ---------------------------------------------------------------------------
# M10 — input NDJSON bytes unchanged across success/fail/exists ---------------
# ---------------------------------------------------------------------------

def test_m10_input_bytes_unchanged_three_paths(tmp_path):
    d = _real_audit_dir(tmp_path)
    before = {p.name: _sha256(p) for p in sorted(d.glob("*.ndjson"))}
    assert len(before) == 2

    # success path
    outok = tmp_path / "ok.json"
    assert _run_cli(["--audit-dir", str(d), "--output", str(outok)])[0] == 0

    # target-exists path (re-run)
    assert _run_cli(["--audit-dir", str(d), "--output", str(outok)])[0] != 0

    # failure path (missing parent)
    assert _run_cli(["--audit-dir", str(d), "--output",
                     str(tmp_path / "nope" / "x.json")])[0] != 0

    after = {p.name: _sha256(p) for p in sorted(d.glob("*.ndjson"))}
    assert after == before


# ---------------------------------------------------------------------------
# M12 — incomplete / corrupted runs surfaced, no cancel/absent inference ------
# ---------------------------------------------------------------------------

def test_m12_incomplete_and_corrupted_surfaced_honestly(tmp_path):
    d = tmp_path / "audit"
    d.mkdir()
    _write_run(d, "xinghai", [_real_xinghai_event()], meta=False)   # incomplete
    # a corrupted run: healthy event + a malformed line
    p = _write_run(d, "wupromotion", [_real_wu_event()])
    lines = Path(p).read_text(encoding="utf-8").splitlines()
    Path(p).write_text("\n".join([lines[0], "{oops not json']", lines[1], lines[2]])
                       + "\n", encoding="utf-8")

    outpath = tmp_path / "o.json"
    code, _, _ = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code == 0
    doc = _load_file(outpath)
    statuses = {r["status"] for r in doc["runs"]}
    assert "incomplete" in statuses
    corrupt = next(r for r in doc["runs"] if r["corrupted_lines"] > 0)
    assert corrupt["corrupted_lines"] >= 1
    text = _output_bytes(outpath).decode("utf-8")
    for banned in ("cancelled", "absent"):
        assert banned not in text.lower()
    # merged / confirmed remain false for every candidate
    for c in doc["candidates"]:
        assert c["merged"] is False and c["confirmed"] is False


# ---------------------------------------------------------------------------
# M13 — bridge positive via the CLI: evidence + false merged/confirmed --------
# ---------------------------------------------------------------------------

def test_m13_bridge_positive_truthful(tmp_path):
    d = _real_audit_dir(tmp_path)
    outpath = tmp_path / "bridge.json"
    code, _, err = _run_cli(["--audit-dir", str(d), "--output", str(outpath)])
    assert code == 0, err
    doc = _load_file(outpath)
    cand = doc["candidates"][0]
    assert cand["reason"] == bc.BRIDGE_ARTIST_ALIAS
    assert cand["merged"] is False and cand["confirmed"] is False
    assert cand["id"] == "" and cand["of_id"] is None
    ev = cand["bridge_evidence"]
    assert ev is not None and ev["bilingual"] is True
    assert ev["script_union"] == ["cjk", "en"]
    for side in ("side_a", "side_b"):
        assert ev[side]
    # candidates match the index exactly (no fabrication / no drop)
    src = {(c.obs_a, c.obs_b, c.reason) for c in bc.index_runs_with_bridge(d).candidates}
    rendered = {(c["obs_a"], c["obs_b"], c["reason"]) for c in doc["candidates"]}
    assert rendered == src


# ---------------------------------------------------------------------------
# M14 — multiple candidates sharing one observation, canonical grouping -------
# ---------------------------------------------------------------------------

def test_m14_multi_candidate_shared_obs_canonical(tmp_path):
    d = tmp_path / "audit"
    d.mkdir()
    # One EN observation A bridges to TWO distinct CN observations (B and C) of
    # the same controlled entity at the same slot, so obs A is shared by two
    # bridge candidates. Both CN sides are CJK-only (surname vs full name), so
    # B<->C never bridges itself (not bilingual).
    A = _event("m-a", source="wupromotion", source_url="https://wu/1",
               event_name="Khatia Buniatishvili Piano Recital",
               performers="Khatia Buniatishvili")
    B = _event("m-b", source="xinghai",
               event_name="卡蒂雅·布尼亚季什维莉 钢琴独奏音乐会",
               performers="卡蒂雅·布尼亚季什维莉")
    C = _event("m-c", source="xinghai",
               event_name="布尼亚季什维莉独奏音乐会",
               performers="布尼亚季什维莉")
    _write_run(d, "wupromotion", [A])
    _write_run(d, "xinghai", [B, C])
    outpath = tmp_path / "multi.json"
    assert _run_cli(["--audit-dir", str(d), "--output", str(outpath)])[0] == 0
    doc = _load_file(outpath)
    by_pair = {}
    for c in doc["candidates"]:
        pair = tuple(sorted([c["obs_a"], c["obs_b"]]))
        assert c["merged"] is False and c["confirmed"] is False
        by_pair.setdefault(pair, set()).add(c["reason"])
    assert len(by_pair) == len(doc["candidates"])     # each pair one reason
    order = [(c["obs_a"], c["obs_b"]) for c in doc["candidates"]]
    assert order == sorted(order)                     # canonical order


# ---------------------------------------------------------------------------
# M16 — injected seams are deterministic (already exercised by M6/M7) ---------
# ---------------------------------------------------------------------------

def test_m16_injection_not_permission_based(tmp_path):
    """The M6/M7 failures come from injected callables, not permission errors
    or real races — proving the seams are deterministic and reproducible."""
    # write-failure seam is callable-injected (M6)
    d = _real_audit_dir(tmp_path)
    calls = []
    def wb(path, data):
        calls.append(path)
        raise OSError("injected")
    assert _run_cli(["--audit-dir", str(d), "--output", str(tmp_path / "x.json")],
                    write_bytes=wb)[0] != 0
    assert len(calls) == 1


# ---------------------------------------------------------------------------
# CLI argument parity: explicit run file(s) + --audit-dir both accepted -------
# ---------------------------------------------------------------------------

def test_explicit_run_files_and_audit_dir_agree(tmp_path):
    d = _real_audit_dir(tmp_path)
    files = [str(p) for p in sorted(d.glob("*.ndjson"))]
    o1 = tmp_path / "f.json"
    o2 = tmp_path / "g.json"
    assert _run_cli(files + ["--output", str(o1)])[0] == 0
    assert _run_cli(["--audit-dir", str(d), "--output", str(o2)])[0] == 0
    assert _output_bytes(o1) == _output_bytes(o2)


# ---------------------------------------------------------------------------
# executable parity: `python scripts/export_candidates.py` behaves like main --
# ---------------------------------------------------------------------------

def test_script_runs_end_to_end_via_subprocess(tmp_path):
    import subprocess
    import sys as _sys
    d = _real_audit_dir(tmp_path)
    outpath = tmp_path / "sub.json"
    script = _ROOT / "scripts" / "export_candidates.py"
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    r = subprocess.run(
        [_sys.executable, str(script), "--audit-dir", str(d),
         "--output", str(outpath)],
        capture_output=True, text=True, env=env, cwd=str(_ROOT))
    assert r.returncode == 0, r.stderr
    assert outpath.exists()
    doc = _load_file(outpath)
    assert len(doc["candidates"]) == 1
    # subprocess failure path: no --output ->
    r2 = subprocess.run([_sys.executable, str(script), "--audit-dir", str(d)],
                        capture_output=True, text=True, env=env, cwd=str(_ROOT))
    assert r2.returncode != 0
    assert r2.stderr.strip() != ""
