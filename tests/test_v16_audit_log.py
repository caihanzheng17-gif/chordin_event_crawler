import importlib.util
import io
import json
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from chordins_core.models.event import Event
from chordins_core.pipeline import audit_log


_SMOKE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "szdjy_smoke.py"
_SZBO_SMOKE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "szbo_smoke.py"


def _load_smoke():
    """Import scripts/szdjy_smoke without letting its top-level sys.stdout
    reassignment clobber the test process stream. The smoke does
    `sys.stdout = io.TextIOWrapper(sys.stdout.buffer, ...)` at import; we make
    TextIOWrapper a passthrough during exec so that line self-assigns the real
    stdout (no wrapper object created -> no buffer is closed on GC)."""
    return _load_smoke_module("szdjy_smoke", _SMOKE_PATH)


def _load_szbo_smoke():
    """Import scripts/szbo_smoke with the same passthrough trick (the SZBO
    smoke also reassigns sys.stdout at import; it additionally parses args with
    --audit-dir, so main() takes argv)."""
    return _load_smoke_module("szbo_smoke", _SZBO_SMOKE_PATH)


def _load_smoke_module(name, path):
    real_out, real_err = sys.stdout, sys.stderr
    real_wrapper = io.TextIOWrapper

    def passthrough(buffer, *args, **kwargs):
        return sys.stdout

    io.TextIOWrapper = passthrough
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        io.TextIOWrapper = real_wrapper
        sys.stdout, sys.stderr = real_out, real_err


def _run_smoke(main_fn, argv):
    """Run smoke main under captured stdout/stderr, restoring streams after."""
    out, err = io.StringIO(), io.StringIO()
    real_out, real_err = sys.stdout, sys.stderr
    try:
        sys.stdout, sys.stderr = out, err
        code = main_fn(argv)
    finally:
        sys.stdout, sys.stderr = real_out, real_err
    return code, out.getvalue(), err.getvalue()


@pytest.fixture
def smoke(monkeypatch, tmp_path):
    from chordins_core.sources import szdjy

    mod = _load_smoke()
    fetch_list_calls = {"n": 0}

    def make_show(index, url):
        return SimpleNamespace(id=f"s{index}", title=f"show {index}",
                               source_url=url, buy_url=None)

    monkeypatch.setattr(szdjy, "fetch_list",
                        lambda: (fetch_list_calls.__setitem__("n", fetch_list_calls["n"] + 1)
                                 or "<html>"))
    monkeypatch.setattr(szdjy, "discover",
                        lambda html, today=None: [make_show(i, f"https://example.test/{i}")
                                                  for i in range(3)])

    def fake_fetch_detail(url):
        return "<detail>"

    def fake_build(html, show, today=None):
        ev = Event(event_id=f"p-{show.id}", event_name=f"Event {show.id}",
                   event_date="2026-11-20", start_time="20:00", city=szdjy.CITY,
                   venue=szdjy.CANONICAL_VENUE, source="szdjy",
                   source_url=show.source_url, last_updated="2026-10-15T10:00:00+08:00")
        return [ev]

    monkeypatch.setattr(szdjy, "fetch_detail", fake_fetch_detail)
    monkeypatch.setattr(szdjy, "build_events_from_detail", fake_build)
    return SimpleNamespace(mod=mod, szdjy=szdjy, fetch_list_calls=fetch_list_calls)


def _find_run_files(directory):
    return sorted(Path(directory).glob("*.ndjson"))


def make_event(**updates):
    values = {
        "event_id": "p-123",
        "event_name": "Test concert",
        "event_date": "2026-11-20",
        "start_time": "20:00",
        "city": "深圳",
        "venue": "深圳大剧院",
        "source": "szdjy",
        "source_url": "https://example.test/event/1",
        "last_updated": "2026-10-15T10:00:00+08:00",
    }
    values.update(updates)
    return Event(**values)


def begin(tmp_path):
    return audit_log.start("szdjy", "2026-10-15T10:00:00+08:00",
                           "szdjy_smoke@v1.6-b1", tmp_path)


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_duplicate_events_are_kept_as_distinct_rows(tmp_path):
    run_id, run = begin(tmp_path)
    one = make_event()
    run.append_event(one, "2026-10-15T10:01:00+08:00")
    run.append_event(one, "2026-10-15T10:01:01+08:00")
    run.finish("ok_with_output", 2, 0, "2026-10-15T10:02:00+08:00")

    rows = read_rows(run.path)
    event_rows = [row for row in rows if row["type"] == "event"]
    assert [row["seq"] for row in event_rows] == [0, 1]
    assert [row["obs_id"] for row in event_rows] == [f"{run_id}:0", f"{run_id}:1"]
    assert event_rows[0]["event_json"] == event_rows[1]["event_json"]
    assert event_rows[0]["snapshot_hash"] == event_rows[1]["snapshot_hash"]


@pytest.mark.parametrize("outcome,count,errors", [
    ("ok_zero", 0, 0),
    ("partial_failure", 0, 1),
    ("partial_failure", 1, 1),
    ("full_failure", 0, 0),
])
def test_outcome_values_and_counts_are_persisted(tmp_path, outcome, count, errors):
    _, run = begin(tmp_path)
    for index in range(count):
        run.append_event(make_event(), f"2026-10-15T10:01:0{index}+08:00")
    run.finish(outcome, count, errors, "2026-10-15T10:02:00+08:00")
    meta = read_rows(run.path)[-1]
    assert meta["type"] == "run_meta"
    assert meta["outcome"] == outcome
    assert meta["events_emitted"] == count
    assert meta["page_errors"] == errors


def test_null_source_url_is_preserved_and_mirrored(tmp_path):
    _, run = begin(tmp_path)
    event = make_event(source_url=None)
    row = run.append_event(event, "2026-10-15T10:01:00+08:00")
    run.finish("ok_with_output", 1, 0, "2026-10-15T10:02:00+08:00")
    assert row["source_url"] is None
    assert row["event_json"]["source_url"] is None


def test_p_to_f_snapshots_are_not_rewritten_or_merged(tmp_path):
    _, first = begin(tmp_path)
    first.append_event(make_event(event_id="p-123"), "2026-10-15T10:01:00+08:00")
    first.finish("ok_with_output", 1, 0, "2026-10-15T10:02:00+08:00")
    _, second = begin(tmp_path)
    second.append_event(make_event(event_id="f-456"), "2026-10-15T10:03:00+08:00")
    second.finish("ok_with_output", 1, 0, "2026-10-15T10:04:00+08:00")
    assert audit_log.replay(first.path)["events"][0]["event_id"] == "p-123"
    assert audit_log.replay(second.path)["events"][0]["event_id"] == "f-456"


def test_replay_skips_corrupt_rows_and_keeps_order(tmp_path):
    _, run = begin(tmp_path)
    run.append_event(make_event(event_id="p-1"), "2026-10-15T10:01:00+08:00")
    run.append_event(make_event(event_id="p-2"), "2026-10-15T10:01:01+08:00")
    run.finish("ok_with_output", 2, 0, "2026-10-15T10:02:00+08:00")
    content = run.path.read_text(encoding="utf-8")
    lines = content.splitlines()
    run.path.write_text("\n".join([lines[0], lines[1], "{broken", lines[2], lines[3]]) + "\n",
                         encoding="utf-8")

    result = audit_log.replay(run.path)
    assert result["corrupted_lines"] == 1
    assert [event["event_id"] for event in result["events"]] == ["p-1", "p-2"]
    assert result["status"] == "complete"


def test_replay_sorts_by_sequence_not_file_order(tmp_path):
    _, run = begin(tmp_path)
    run.append_event(make_event(event_id="p-1"), "2026-10-15T10:01:00+08:00")
    run.append_event(make_event(event_id="p-2"), "2026-10-15T10:01:01+08:00")
    run.finish("ok_with_output", 2, 0, "2026-10-15T10:02:00+08:00")
    lines = run.path.read_text(encoding="utf-8").splitlines()
    run.path.write_text("\n".join([lines[0], lines[2], lines[1], lines[3]]) + "\n",
                         encoding="utf-8")
    assert [e["event_id"] for e in audit_log.replay(run.path)["events"]] == ["p-1", "p-2"]


def test_header_without_meta_replays_as_derived_incomplete(tmp_path):
    _, run = begin(tmp_path)
    run.abort_close()
    result = audit_log.replay(run.path)
    assert result["status"] == "incomplete"
    assert result["meta"] is None


def test_header_is_durable_before_any_events(tmp_path):
    _, run = begin(tmp_path)
    assert read_rows(run.path)[0]["type"] == "run_header"
    run.abort_close()
    assert audit_log.replay(run.path)["status"] == "incomplete"


def test_event_write_failure_does_not_reuse_observation_id(tmp_path, monkeypatch):
    _, run = begin(tmp_path)
    real_write = audit_log._write_all
    calls = 0

    def fail_once(fd, payload):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("simulated event write error")
        real_write(fd, payload)

    monkeypatch.setattr(audit_log, "_write_all", fail_once)
    with pytest.raises(OSError):
        run.append_event(make_event(event_id="p-failed"), "2026-10-15T10:01:00+08:00")
    run.append_event(make_event(event_id="p-kept"), "2026-10-15T10:01:01+08:00")
    run.finish("ok_with_output", 2, 0, "2026-10-15T10:02:00+08:00")
    result = audit_log.replay(run.path)
    assert run.audit_errors == 1
    assert run.events_recorded == 1
    assert [row["obs_id"] for row in result["event_rows"]] == [f"{run.run_id}:1"]


def test_meta_write_failure_leaves_derived_incomplete(tmp_path, monkeypatch):
    _, run = begin(tmp_path)
    real_write = audit_log._write_all
    calls = 0

    def fail_meta(fd, payload):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("simulated meta write error")
        real_write(fd, payload)

    monkeypatch.setattr(audit_log, "_write_all", fail_meta)
    with pytest.raises(OSError):
        run.finish("ok_zero", 0, 0, "2026-10-15T10:02:00+08:00")
    assert audit_log.replay(run.path)["status"] == "incomplete"


def test_existing_run_path_is_never_overwritten(tmp_path, monkeypatch):
    fixed_id = uuid.UUID("12345678-1234-4234-8234-123456789abc")
    target = tmp_path / f"szdjy-{fixed_id.hex}.ndjson"
    target.write_text("keep me\n", encoding="utf-8")
    monkeypatch.setattr(audit_log.uuid, "uuid4", lambda: fixed_id)
    with pytest.raises(FileExistsError):
        begin(tmp_path)
    assert target.read_text(encoding="utf-8") == "keep me\n"


def test_audit_module_does_not_import_dedup_or_association_layers():
    source = audit_log.__file__
    text = open(source, encoding="utf-8").read()
    assert "from pipeline import dedup" not in text
    assert "dedup_resolution" not in text
    assert "ObservedLink" not in text


def test_smoke_header_failure_exits_before_network(smoke, tmp_path, monkeypatch):
    def fail_start(*args, **kwargs):
        raise OSError("no space")
    monkeypatch.setattr(audit_log, "start", fail_start)
    code, out, err = _run_smoke(smoke.mod.main,
                                ["--audit-dir", str(tmp_path)])
    assert code == 1
    assert smoke.fetch_list_calls["n"] == 0  # network never touched
    assert "AUDIT_ERROR" in err


def test_smoke_discovery_failure_writes_full_failure(smoke, tmp_path, monkeypatch):
    from chordins_core.sources import szdjy

    def boom(*args, **kwargs):
        raise RuntimeError("discovery exploded")
    monkeypatch.setattr(szdjy, "fetch_list", boom)
    code, out, err = _run_smoke(smoke.mod.main,
                                ["--audit-dir", str(tmp_path)])
    assert code == 1
    files = _find_run_files(tmp_path)
    assert len(files) == 1
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"
    assert result["meta"]["outcome"] == "full_failure"
    assert result["events"] == []


def test_smoke_event_write_failure_keeps_outcome_and_exits_nonzero(smoke, tmp_path, monkeypatch):
    real_append = audit_log.RunHandle.append_event
    calls = {"n": 0}

    def fail_first_append(self, event, observed_at):
        calls["n"] += 1
        if calls["n"] == 1:
            self.audit_errors += 1
            raise OSError("event write failed")
        return real_append(self, event, observed_at)

    monkeypatch.setattr(audit_log, "start", audit_log.start)
    monkeypatch.setattr(audit_log.RunHandle, "append_event", fail_first_append)
    code, out, err = _run_smoke(smoke.mod.main,
                                ["--audit-dir", str(tmp_path)])
    assert code == 1  # audit failure -> non-zero exit
    assert "AUDIT_STATUS=FAILED" in err
    files = _find_run_files(tmp_path)
    result = audit_log.replay(files[0])
    # outcome reflects the fetch result, NOT the audit write failure
    assert result["meta"]["outcome"] == "ok_with_output"
    assert result["meta"]["events_emitted"] >= 1
    # only the second (surviving) event was recorded to disk
    assert len(result["event_rows"]) == 2


def test_smoke_meta_write_failure_keeps_outcome_and_exits_nonzero(smoke, tmp_path, monkeypatch):
    real_finish = audit_log.RunHandle.finish
    calls = {"n": 0}

    def fail_finish(self, *_args, **_kwargs):
        calls["n"] += 1
        self.audit_errors += 1
        raise OSError("meta write failed")

    monkeypatch.setattr(audit_log.RunHandle, "finish", fail_finish)
    code, out, err = _run_smoke(smoke.mod.main,
                                ["--audit-dir", str(tmp_path)])
    assert code == 1
    assert "AUDIT_STATUS=FAILED" in err
    files = _find_run_files(tmp_path)
    assert audit_log.replay(files[0])["status"] == "incomplete"


def test_smoke_without_audit_dir_writes_nothing(smoke, tmp_path):
    code, out, err = _run_smoke(smoke.mod.main, [])
    assert code == 0
    assert _find_run_files(tmp_path) == []
    assert "AUDIT_STATUS" not in out
    assert "AUDIT_STATUS" not in err


def test_smoke_ok_zero_outcome(tmp_path, monkeypatch):
    from chordins_core.sources import szdjy
    smoke = _load_smoke()
    monkeypatch.setattr(szdjy, "fetch_list", lambda: "<html>")
    monkeypatch.setattr(szdjy, "discover", lambda html, today=None: [])
    code, out, err = _run_smoke(smoke.main, ["--audit-dir", str(tmp_path)])
    assert code == 0
    files = _find_run_files(tmp_path)
    result = audit_log.replay(files[0])
    assert result["meta"]["outcome"] == "ok_zero"
    assert result["events"] == []


# ---------------------------------------------------------------------------
# V1.6-B2: source-derived filename prefixes + source_key -------------------------
# ---------------------------------------------------------------------------

def test_source_derived_filename_prefix_szdjy_and_szbo(tmp_path):
    _, run = audit_log.start("szdjy", "2026-10-15T10:00:00+08:00",
                             "test@v1.6-b2", tmp_path)
    _, run2 = audit_log.start("szbo", "2026-10-15T10:00:00+08:00",
                              "test@v1.6-b2", tmp_path)
    # exact B1 naming kept byte-identical: szdjy-<uuid4hex>.ndjson
    assert run.path.name.startswith("szdjy-") and run.path.name.endswith(".ndjson")
    assert run2.path.name.startswith("szbo-") and run2.path.name.endswith(".ndjson")
    assert run2.path.name != run.path.name          # separate files, never merged
    # both run ids are uuid4 hex (32 hex chars) after "<prefix>-"
    hex1 = run.path.stem[len("szdjy-"):]
    hex2 = run2.path.stem[len("szbo-"):]
    assert hex1 != hex2
    assert len(hex1) == 32 and len(hex2) == 32
    assert set(hex1) <= set("0123456789abcdef")
    assert set(hex2) <= set("0123456789abcdef")


@pytest.mark.parametrize("source,expect", [
    ("szdjy", "szdjy"),
    ("szbo", "szbo"),
    ("n-c-p-a", "n-c-p-a"),
    ("a b c", "a_b_c"),
    ("szbo.com.cn", "szbo_com_cn"),
])
def test_safe_prefix_scrubs_to_legal_names(source, expect):
    assert audit_log._safe_prefix(source) == expect


@pytest.mark.parametrize("bad", ["", "   ", ".", "..", "...", "/", "a/b", "a\\b",
                                 "../../etc", "a.b/c", "..\\x", " "])
def test_safe_prefix_rejects_dangerous_sources(bad):
    with pytest.raises(ValueError):
        audit_log._safe_prefix(bad)


def test_start_rejects_invalid_source_without_creating_file(tmp_path):
    with pytest.raises(ValueError):
        audit_log.start("", "2026-10-15T10:00:00+08:00", "test@v1.6-b2", tmp_path)
    assert _find_run_files(tmp_path) == []


def test_source_derived_prefix_never_overwrites_existing_run(tmp_path, monkeypatch):
    # a pre-existing file under the SAME source prefix must never be clobbered
    from chordins_core.sources import szbo
    real_prefix = audit_log._safe_prefix(szbo.SOURCE_NAME)
    fixed_id = uuid.UUID("22345678-1234-4234-8234-123456789abc")
    target = tmp_path / f"{real_prefix}-{fixed_id.hex}.ndjson"
    target.write_text("keep me\n", encoding="utf-8")
    monkeypatch.setattr(audit_log.uuid, "uuid4", lambda: fixed_id)
    with pytest.raises(FileExistsError):
        audit_log.start(szbo.SOURCE_NAME, "2026-10-15T10:00:00+08:00",
                        "test@v1.6-b2", tmp_path)
    assert target.read_text(encoding="utf-8") == "keep me\n"  # untouched


def test_encode_decode_source_key_round_trip():
    assert audit_log._decode_source_key(
        audit_log._encode_source_key("24255", "955245")) == ("24255", "955245")
    # both components are pure digits -> the ":" separator is unambiguous
    assert audit_log._encode_source_key("24255", "955245") == "24255:955245"


def test_encode_source_key_requires_both_components():
    with pytest.raises(ValueError):
        audit_log._encode_source_key("", "955245")
    with pytest.raises(ValueError):
        audit_log._encode_source_key("24255", "")


# ---------------------------------------------------------------------------
# V1.6-B2: source_key on event rows -------------------------------------------
# ---------------------------------------------------------------------------

def test_append_event_with_source_key_writes_row_level_key(tmp_path):
    run_id, run = begin(tmp_path)
    row = run.append_event(make_event(source="szbo"), "2026-10-15T10:01:00+08:00",
                           source_key="24255:955245")
    run.finish("ok_with_output", 1, 0, "2026-10-15T10:02:00+08:00")
    assert row["source_key"] == "24255:955245"
    # source_key is a row-level sibling, NEVER inside the frozen event_json
    assert "source_key" not in row["event_json"]
    replay_event_row = audit_log.replay(run.path)["event_rows"][0]
    assert replay_event_row["source_key"] == "24255:955245"
    # and the replayed event_json (events[]) carries no source_key
    assert "source_key" not in audit_log.replay(run.path)["events"][0]


def test_append_event_without_source_key_omits_field(tmp_path):
    run_id, run = begin(tmp_path)
    row = run.append_event(make_event(source="szbo"), "2026-10-15T10:01:00+08:00")
    run.finish("ok_with_output", 1, 0, "2026-10-15T10:02:00+08:00")
    assert "source_key" not in row          # key omitted, NOT written as null
    assert row.get("source_key") is None
    replay_row = audit_log.replay(run.path)["event_rows"][0]
    assert "source_key" not in replay_row
    assert replay_row.get("source_key") is None


def test_source_key_does_not_affect_snapshot_hash(tmp_path):
    run_id, run = begin(tmp_path)
    ev = make_event(source="szbo")
    row_no_key = run.append_event(ev, "2026-10-15T10:01:00+08:00")
    row_with_key = run.append_event(ev, "2026-10-15T10:01:01+08:00",
                                    source_key="24255:955245")
    run.finish("ok_with_output", 2, 0, "2026-10-15T10:02:00+08:00")
    # identical event_json -> identical snapshot_hash whether or not source_key set
    assert row_no_key["snapshot_hash"] == row_with_key["snapshot_hash"]
    assert row_no_key["event_json"] == row_with_key["event_json"]
    # the hash is still just the payload sha256 (no source_key folded in)
    expected = audit_log._snapshot_hash(ev.to_dict())
    assert row_with_key["snapshot_hash"] == expected
    assert row_no_key["snapshot_hash"] == expected


def test_mixed_run_with_and_without_source_key_replays_cleanly(tmp_path):
    run_id, run = begin(tmp_path)
    run.append_event(make_event(event_id="p-1", source="szbo"),
                     "2026-10-15T10:01:00+08:00", source_key="24090:953398")
    run.append_event(make_event(event_id="p-2", source="szdjy"),
                     "2026-10-15T10:01:01+08:00")   # SZDJY rows carry no key
    run.append_event(make_event(event_id="p-3", source="szbo"),
                     "2026-10-15T10:01:02+08:00", source_key="24255:955245")
    run.finish("ok_with_output", 3, 0, "2026-10-15T10:02:00+08:00")
    result = audit_log.replay(run.path)
    assert result["status"] == "complete"
    assert result["corrupted_lines"] == 0
    rows = result["event_rows"]
    assert [r.get("source_key") for r in rows] == ["24090:953398", None,
                                                   "24255:955245"]
    # event_rows order preserved by seq; events[] (event_json only) never has key
    assert all("source_key" not in e for e in result["events"])


def test_b1_old_row_without_source_key_still_replays(tmp_path):
    """A legacy B1-shaped event row (no source_key field) replays unchanged."""
    run_id, run = begin(tmp_path)
    run.append_event(make_event(event_id="p-legacy", source="szdjy"),
                     "2026-10-15T10:01:00+08:00")
    run.finish("ok_with_output", 1, 0, "2026-10-15T10:02:00+08:00")
    content = run.path.read_text(encoding="utf-8")
    assert "source_key" not in content          # writes exactly like B1 today
    result = audit_log.replay(run.path)
    assert result["events"][0]["event_id"] == "p-legacy"
    assert result["status"] == "complete"


def test_source_key_never_substitutes_for_missing_key(tmp_path):
    """A missing source_key must NOT be backfilled with event_id, hash, title/
    date fingerprint or URL — the field is simply absent. (The event_json
    naturally still holds the real event_id; the point is no source_key is
    synthesized from it at the row level.)"""
    run_id, run = begin(tmp_path)
    ev = make_event(source="szbo")   # has event_id and source_url
    row = run.append_event(ev, "2026-10-15T10:01:00+08:00")
    run.finish("ok_with_output", 1, 0, "2026-10-15T10:02:00+08:00")
    assert "source_key" not in row
    assert row.get("source_key") is None
    # the event_json still carries its real identifiers, unmolested
    assert row["event_json"]["event_id"] == "p-123"
    assert row["event_json"]["source_url"] == ev.source_url


# ---------------------------------------------------------------------------
# V1.6-B2: same project URL multi-session -> independent rows -------------------
# ---------------------------------------------------------------------------

def test_same_source_url_multi_session_independent_rows(tmp_path):
    """One SZBO project URL with N sessions yields N event rows, each with a
    distinct obs_id AND a distinct source_key, never collapsed."""
    from chordins_core.sources import szbo
    run_id, run = begin(tmp_path)
    # 24313 芝加哥 has 8 dated sessions; each is its own event/session and key.
    # build the sessions with the real adapter parser from the real fixture.
    fix = Path(__file__).parents[1] / "chordins_core" / "fixtures" / "szbo"
    body = (fix / "sessions_24313_chicago_musical.json").read_text(encoding="utf-8")
    sessions = szbo.parse_sessions(body, "24313")
    assert len(sessions) >= 2                       # real multi-session production
    dates_times = set()
    for s in sessions:
        dates_times.add((s.event_date, s.start_time))
    assert len(dates_times) == len(sessions)        # never collapsed
    prev = None
    for s in sessions:
        row = run.append_event(
            make_event(event_id=None, source="szbo",
                       event_date=s.event_date, start_time=s.start_time,
                       event_name="芝加哥"),
            "2026-10-15T10:01:00+08:00",
            source_key=audit_log._encode_source_key(s.ticket_id, s.session_id))
        if prev is not None:
            assert row["obs_id"] != prev["obs_id"]
            assert row["source_key"] != prev["source_key"]
        prev = row
    run.finish("ok_with_output", len(sessions), 0, "2026-10-15T10:02:00+08:00")
    result = audit_log.replay(run.path)
    assert len(result["event_rows"]) == len(sessions)
    keys = [r["source_key"] for r in result["event_rows"]]
    assert len(set(keys)) == len(sessions)          # all distinct


# ---------------------------------------------------------------------------
# V1.6-B2: SZBO smoke binds source_key from the SAME session ------------------
# ---------------------------------------------------------------------------

def _szbo_smoke_run(tmp_path, monkeypatch, sessions, build_fn):
    """Run the SZBO smoke with injectable szbo functions under --audit-dir.

    ``build_fn(session)`` is called with the exact Session object in scope at
    the point the smoke builds the Event; it returns a single Event. Returns
    (code, captured_sessions, replay_result)."""
    from chordins_core.sources import szbo
    mod = _load_szbo_smoke()
    call = {"sessions": []}
    monkeypatch.setattr(szbo, "discover",
                        lambda calendar_fetch=None, today=None: [
                            szbo.CalendarEntry(
                                ticket_id="24313", name="芝加哥", category="音乐会",
                                hall="歌剧厅", day="24", week="周六", time="19:30",
                                link="/piao/4/24313.html")])
    monkeypatch.setattr(szbo, "fetch_sessions", lambda ticket_id: "<sessions>")
    monkeypatch.setattr(szbo, "parse_sessions", lambda body, ticket_id: sessions)
    monkeypatch.setattr(szbo, "fetch_prices", lambda session_id: "<prices>")
    monkeypatch.setattr(szbo, "parse_prices", lambda body: (None, "ON_SALE"))
    monkeypatch.setattr(szbo, "_build_from",
                        lambda entry, session, today=None: (
                            call["sessions"].append(session) or build_fn(session)))
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    return code, call["sessions"], err


def test_szbo_smoke_binds_source_key_from_the_building_session(tmp_path, monkeypatch):
    from chordins_core.sources import szbo
    s1 = szbo.Session(ticket_id="24313", session_id="955166",
                      date_display="2026年10月24日（周六）19:30",
                      event_date="2026-10-24", start_time="19:30",
                      ticket_status="ON_SALE")
    s2 = szbo.Session(ticket_id="24313", session_id="955127",
                      date_display="2026年10月24日（周六）14:30",
                      event_date="2026-10-24", start_time="14:30",
                      ticket_status="ON_SALE")

    def build(session):
        return make_event(event_id=f"p-{session.session_id}", source="szbo",
                          event_date=session.event_date,
                          start_time=session.start_time,
                          event_name="芝加哥")

    code, seen, err = _szbo_smoke_run(tmp_path, monkeypatch, [s1, s2], build)
    assert code == 0
    assert len(seen) == 2
    files = _find_run_files(tmp_path)
    assert len(files) == 1 and files[0].name.startswith("szbo-")
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"
    assert result["meta"]["outcome"] == "ok_with_output"
    # each event row's source_key is EXACTLY the key of the SAME session object
    # that _build_from received for that event — never guessed from title/date/url
    keys = [r["source_key"] for r in result["event_rows"]]
    built_keys = [audit_log._encode_source_key(s.ticket_id, s.session_id)
                  for s in seen]
    assert keys == built_keys          # row i's key == session i's key, in order
    # and every key is distinct because the two sessions are distinct
    assert len(set(keys)) == len(keys)


def test_szbo_smoke_omits_key_for_missing_session_component(tmp_path, monkeypatch):
    """If a session lacks either key component, the smoke must not append a
    key at all (no fabricated source_key, no fallback to other fingerprints)."""
    from chordins_core.sources import szbo
    s = szbo.Session(ticket_id="", session_id="",
                     date_display="2026年11月1日（周日）20:00",
                     event_date="2026-11-01", start_time="20:00",
                     ticket_status="UNKNOWN")

    def build(session):
        return make_event(event_id="p-x", source="szbo",
                          event_date=session.event_date,
                          start_time=session.start_time, event_name="X")

    code, _, err = _szbo_smoke_run(tmp_path, monkeypatch, [s], build)
    assert code == 0
    files = _find_run_files(tmp_path)
    row = audit_log.replay(files[0])["event_rows"][0]
    assert "source_key" not in row          # omitted, not fabricated


def test_szbo_smoke_without_audit_dir_writes_nothing(tmp_path, monkeypatch):
    from chordins_core.sources import szbo
    mod = _load_szbo_smoke()
    monkeypatch.setattr(szbo, "discover",
                        lambda calendar_fetch=None, today=None: [])
    monkeypatch.setattr(szbo, "fetch_sessions", lambda ticket_id: "<sessions>")
    monkeypatch.setattr(szbo, "parse_sessions", lambda body, ticket_id: [])
    code, out, err = _run_smoke(mod.main, [])
    assert code == 0
    assert _find_run_files(tmp_path) == []
    assert "AUDIT_STATUS" not in out and "AUDIT_STATUS" not in err


def test_szbo_smoke_start_failure_exits_before_network(tmp_path, monkeypatch):
    from chordins_core.sources import szbo
    mod = _load_szbo_smoke()
    calls = {"discover": 0}
    monkeypatch.setattr(audit_log, "start", lambda *a, **k: (_ for _ in ()).throw(
        OSError("no space")))
    monkeypatch.setattr(szbo, "discover",
                        lambda *a, **k: calls.__setitem__("discover", 1) or [])
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    assert code == 1
    assert calls["discover"] == 0           # network never touched
    assert "AUDIT_ERROR" in err


def test_szbo_smoke_discovery_failure_writes_full_failure(tmp_path, monkeypatch):
    from chordins_core.sources import szbo
    mod = _load_szbo_smoke()
    monkeypatch.setattr(szbo, "discover", lambda *a, **k: (_ for _ in ()).throw(
        szbo.SzboError("discovery exploded")))
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    assert code == 1
    files = _find_run_files(tmp_path)
    assert len(files) == 1
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"
    assert result["meta"]["outcome"] == "full_failure"
    assert result["events"] == []


def test_szbo_smoke_zero_events_is_complete_not_incomplete(tmp_path, monkeypatch):
    """A successful fetch that happens to yield no events (e.g. all sessions in
    the past / none produced) is 'complete', never 'incomplete' — 'incomplete'
    only means a run whose header has no final run_meta."""
    from chordins_core.sources import szbo
    mod = _load_szbo_smoke()
    monkeypatch.setattr(szbo, "discover",
                        lambda calendar_fetch=None, today=None: [
                            szbo.CalendarEntry(
                                ticket_id="24255", name="Past", category="音乐会",
                                hall="多功能厅", day="1", week="日", time="15:00",
                                link="/piao/4/24255.html")])
    monkeypatch.setattr(szbo, "fetch_sessions", lambda ticket_id: "<sessions>")
    monkeypatch.setattr(szbo, "parse_sessions",
                        lambda body, ticket_id: [
                            szbo.Session(ticket_id="24255", session_id="955245",
                                         date_display="2026年1月1日（四）15:00",
                                         event_date="2026-01-01",
                                         start_time="15:00")])
    monkeypatch.setattr(szbo, "fetch_prices", lambda session_id: "<prices>")
    monkeypatch.setattr(szbo, "parse_prices", lambda body: (None, "UNKNOWN"))
    # _build_from returns None for a past session -> zero events, run completes
    monkeypatch.setattr(szbo, "_build_from", lambda e, s, today=None: None)
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    assert code == 0
    files = _find_run_files(tmp_path)
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"        # NOT "incomplete"
    assert result["meta"]["outcome"] == "ok_zero"
    assert result["event_rows"] == []


# ---------------------------------------------------------------------------
# V1.6-B3: Wu Promotion + Xinghai smokes — observation-only audit slices --------
# B3 writes one append-only Event snapshot per run for each smoke when an
# explicit --audit-dir is given, so the SAME real cross-source performance
# (e.g. Wu Promotion <-> Xinghai Guangzhou Khatia 2026-11-12) is observable
# from both sources. It does NO matching / candidate / merge — only persisted
# observation. Neither smoke passes a source_key (Wu's URL is article-level;
# Xinghai's session key is not reachable on the smoke call path — never inferred
# from Event fields after the fact). Without --audit-dir the original behaviour
# is preserved and nothing is written. pipeline/audit_log.py is untouched.
# ---------------------------------------------------------------------------

_WU_SMOKE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "wu_promotion_smoke.py"
_XINGHAI_SMOKE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "xinghai_smoke.py"


def _load_wu_smoke():
    return _load_smoke_module("wu_promotion_smoke", _WU_SMOKE_PATH)


def _load_xinghai_smoke():
    return _load_smoke_module("xinghai_smoke", _XINGHAI_SMOKE_PATH)


def make_wu_event(**updates):
    values = {
        "event_id": "w-1437-gz-1",
        "event_name": "Khatia Buniatishvili Piano Recital",
        "event_date": "2026-11-12",
        "start_time": "20:00",
        "city": "广州",
        "venue": None,
        "source": "wupromotion",
        "source_url": "https://wupromotion.com/en/news/1437",
        "last_updated": "2026-10-16T10:00:00+08:00",
    }
    values.update(updates)
    return Event(**values)


def make_xinghai_event(**updates):
    values = {
        "event_id": "x-22010-1",
        "event_name": "卡蒂娅·布尼亚季什维莉钢琴独奏音乐会",
        "event_date": "2026-11-12",
        "start_time": "20:00",
        "city": "广州",
        "venue": "星海音乐厅",
        "source": "xinghai",
        "source_url": "",
        "last_updated": "2026-10-16T10:00:00+08:00",
    }
    values.update(updates)
    return Event(**values)


def _wu_smoke_fixture(mod, monkeypatch, events_fn, win_offsets=(8, 15)):
    """Wire the Wu smoke onto off-line fakes. ``events_fn()`` returns the list of
    Events ``build_events_from_article`` should yield for each inspected news id."""
    calls = {"fetch_news": 0, "fetch_homepage": 0}
    win = SimpleNamespace(year=2026, month=11, start_day=win_offsets[0],
                          end_day=win_offsets[1])
    monkeypatch.setattr(mod, "fetch_homepage",
                        lambda: calls.__setitem__("fetch_homepage",
                                                  calls["fetch_homepage"] + 1) or "<home>")
    monkeypatch.setattr(mod, "parse_homepage_windows",
                        lambda home: {"Khatia Buniatishvili Piano Recital": win})
    monkeypatch.setattr(mod, "fetch_news",
                        lambda news_id: calls.__setitem__("fetch_news",
                                                          calls["fetch_news"] + 1) or "<article>")
    monkeypatch.setattr(mod, "parse_article",
                        lambda html, news_id: SimpleNamespace(
                            title="Khatia Buniatishvili Piano Recital"))
    monkeypatch.setattr(mod, "_group_from_title", lambda title: "Khatia")
    monkeypatch.setattr(mod, "match_tour_window",
                        lambda group, windows: ("Khatia Buniatishvili Piano Recital", win))
    monkeypatch.setattr(mod, "build_events_from_article",
                        lambda html, news_id, window, today=None, cities=None: events_fn())
    return mod, calls


def _xinghai_smoke_fixture(mod, monkeypatch, events_fn, programs=None, fail_crawl=None):
    """Wire the Xinghai smoke onto off-line fakes. ``events_fn(prog)`` returns the
    list of Events ``crawl_program`` should yield for a drill-down program."""
    from chordins_core.sources.xinghai import DiscoveredProgram
    calls = {"fetch_discovery": 0}

    def fake_crawl(prog):
        if fail_crawl:
            raise fail_crawl
        return events_fn(prog)

    monkeypatch.setattr(mod, "fetch_discovery",
                        lambda: calls.__setitem__("fetch_discovery",
                                                  calls["fetch_discovery"] + 1) or {"data": []})
    monkeypatch.setattr(mod, "discover",
                        lambda payload, today=None: programs
                        if programs is not None else [])
    monkeypatch.setattr(mod, "fetch_schedule_dates",
                        lambda pid: SimpleNamespace(dates=[]))
    monkeypatch.setattr(mod, "fetch_sessions", lambda pid, d: [])
    monkeypatch.setattr(mod, "crawl_program", fake_crawl)
    return mod, calls


def test_wu_smoke_without_audit_dir_writes_nothing(tmp_path, monkeypatch):
    mod, _ = _wu_smoke_fixture(_load_wu_smoke(), monkeypatch,
                               lambda: [make_wu_event()])
    code, out, err = _run_smoke(mod.main, ["--today", "2026-01-01"])
    assert code == 0
    assert _find_run_files(tmp_path) == []
    assert "AUDIT_STATUS" not in out and "AUDIT_STATUS" not in err


def test_xinghai_smoke_without_audit_dir_writes_nothing(tmp_path, monkeypatch):
    mod, _ = _xinghai_smoke_fixture(_load_xinghai_smoke(), monkeypatch,
                                    lambda prog: [make_xinghai_event()])
    code, out, err = _run_smoke(mod.main, [])
    assert code == 0
    assert _find_run_files(tmp_path) == []
    assert "AUDIT_STATUS" not in out and "AUDIT_STATUS" not in err


def test_wu_smoke_audit_writes_header_before_network_and_records_events(tmp_path, monkeypatch):
    ev = make_wu_event()
    mod, calls = _wu_smoke_fixture(_load_wu_smoke(), monkeypatch, lambda: [ev])
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path), "--today",
                                           "2026-01-01", "--news-ids", "1437"])
    assert code == 0
    assert calls["fetch_homepage"] >= 1          # network did run after the header
    files = _find_run_files(tmp_path)
    assert len(files) == 1
    assert files[0].name.startswith("wupromotion-") and files[0].name.endswith(".ndjson")
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"
    assert result["header"]["type"] == "run_header"
    assert result["meta"]["outcome"] == "ok_with_output"
    assert len(result["event_rows"]) == 1
    row = result["event_rows"][0]
    assert row["source"] == "wupromotion"
    assert "source_key" not in row                # Wu never writes a source_key
    # the frozen Event payload is preserved verbatim
    assert row["event_json"]["event_name"] == "Khatia Buniatishvili Piano Recital"
    assert row["event_json"]["source_url"] == "https://wupromotion.com/en/news/1437"
    assert row["event_json"]["event_date"] == "2026-11-12"
    assert row["event_json"]["city"] == "广州"
    # snapshot_hash is exactly the payload sha256 (observation fields excluded)
    assert row["snapshot_hash"] == audit_log._snapshot_hash(ev.to_dict())


def test_xinghai_smoke_audit_writes_header_before_network_and_records_events(tmp_path, monkeypatch):
    ev = make_xinghai_event()
    mod, calls = _xinghai_smoke_fixture(_load_xinghai_smoke(), monkeypatch,
                                        lambda prog: [ev])
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path),
                                           "--programs", "22010"])
    assert code == 0
    assert calls["fetch_discovery"] >= 1
    files = _find_run_files(tmp_path)
    assert len(files) == 1
    assert files[0].name.startswith("xinghai-") and files[0].name.endswith(".ndjson")
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"
    assert result["meta"]["outcome"] == "ok_with_output"
    assert len(result["event_rows"]) == 1
    row = result["event_rows"][0]
    assert row["source"] == "xinghai"
    assert "source_key" not in row
    assert row["event_json"]["event_name"] == "卡蒂娅·布尼亚季什维莉钢琴独奏音乐会"
    assert row["event_json"]["venue"] == "星海音乐厅"
    assert row["event_json"]["event_date"] == "2026-11-12"
    assert row["snapshot_hash"] == audit_log._snapshot_hash(ev.to_dict())


def test_wu_header_failure_exits_before_network(tmp_path, monkeypatch):
    mod, calls = _wu_smoke_fixture(_load_wu_smoke(), monkeypatch, lambda: [])
    def fail_start(*args, **kwargs):
        raise OSError("no space")
    monkeypatch.setattr(audit_log, "start", fail_start)
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    assert code == 1
    assert calls["fetch_homepage"] == 0           # network never touched
    assert "AUDIT_ERROR" in err


def test_xinghai_header_failure_exits_before_network(tmp_path, monkeypatch):
    mod, calls = _xinghai_smoke_fixture(_load_xinghai_smoke(), monkeypatch,
                                        lambda prog: [])
    def fail_start(*args, **kwargs):
        raise OSError("no space")
    monkeypatch.setattr(audit_log, "start", fail_start)
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    assert code == 1
    assert calls["fetch_discovery"] == 0          # network never touched
    assert "AUDIT_ERROR" in err


def test_wu_same_url_multi_event_rows_not_collapsed(tmp_path, monkeypatch):
    """Same article-level source_url with N stop Events -> N distinct rows."""
    ev1 = make_wu_event(event_id="w-1", event_date="2026-11-12", start_time="20:00")
    ev2 = make_wu_event(event_id="w-2", event_date="2026-11-13", start_time="20:00")
    mod, _ = _wu_smoke_fixture(_load_wu_smoke(), monkeypatch, lambda: [ev1, ev2])
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path), "--today",
                                           "2026-01-01", "--news-ids", "1437"])
    assert code == 0
    files = _find_run_files(tmp_path)
    result = audit_log.replay(files[0])
    assert len(result["event_rows"]) == 2
    ids = [r["obs_id"] for r in result["event_rows"]]
    assert len(set(ids)) == 2                      # distinct observations, never merged
    # same source_url both events, but two distinct event_json dates
    urls = {r["source_url"] for r in result["event_rows"]}
    assert urls == {"https://wupromotion.com/en/news/1437"}
    assert {r["event_json"]["event_date"] for r in result["event_rows"]} == {
        "2026-11-12", "2026-11-13"}


def test_wu_discovery_failure_writes_full_failure(tmp_path, monkeypatch):
    mod, _ = _wu_smoke_fixture(_load_wu_smoke(), monkeypatch, lambda: [])
    from chordins_core.sources.wu_promotion import WuPromotionError
    monkeypatch.setattr(mod, "fetch_homepage",
                        lambda: (_ for _ in ()).throw(WuPromotionError("boom")))
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    assert code == 1
    files = _find_run_files(tmp_path)
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"
    assert result["meta"]["outcome"] == "full_failure"
    assert result["events"] == []


def test_xinghai_discovery_failure_writes_full_failure(tmp_path, monkeypatch):
    mod, _ = _xinghai_smoke_fixture(_load_xinghai_smoke(), monkeypatch,
                                    lambda prog: [])
    monkeypatch.setattr(mod, "fetch_discovery",
                        lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    assert code == 1
    files = _find_run_files(tmp_path)
    result = audit_log.replay(files[0])
    assert result["meta"]["outcome"] == "full_failure"
    assert result["events"] == []


def test_xinghai_crawl_failure_persists_partial_outcome(tmp_path, monkeypatch):
    """A per-program crawl exception -> outcome=partial_failure (audit still
    completes, so exit is 0 — matching the szdjy/szbo semantics where a non-zero
    exit is reserved for audit write failures, not counted page/program errors)."""
    mod, _ = _xinghai_smoke_fixture(
        _load_xinghai_smoke(), monkeypatch, lambda prog: [make_xinghai_event()],
        programs=[], fail_crawl=RuntimeError("program exploded"))
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path)])
    assert code == 0                                # partial_failure, audit OK
    files = _find_run_files(tmp_path)
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"
    assert result["meta"]["outcome"] == "partial_failure"
    assert result["event_rows"] == []


# ---------------------------------------------------------------------------
# V1.7-B0 fix: Xinghai smoke display-output encoding must not skip run_meta.
#
# Real V1.7-B0 finding: the Xinghai smoke already appended its event row, but the
# final "Sample Events" console print raised UnicodeEncodeError on a GBK Windows
# terminal for the half-width yen sign ``¥`` (U+00A5, not in GBK) in ticket_price,
# BEFORE audit.finish() ran — so the NDJSON run had no run_meta and replayed as
# "incomplete". The fix routes all diagnostic output through an encoding-safe
# _safe_print (replaces un-encodable chars), so *display output* failure can never
# mask a successful crawl+record and never skips run_meta. Data/audit failures
# keep their own explicit handling and are NOT silenced.
# ---------------------------------------------------------------------------

class _GbkStrictIO:
    """Minimal stand-in for a strict GBK Windows console stream.

    ``encoding == "gbk"`` and ``write`` raises ``UnicodeEncodeError`` for any
    character GBK cannot encode (e.g. the half-width yen sign ``¥`` U+00A5).
    Reproduces the real terminal the V1.7-B0 bug manifested on, without any
    network request (test double per scope)."""
    encoding = "gbk"

    def __init__(self):
        self.buffer = []

    def write(self, text):
        text.encode("gbk")                          # raises if not encodable
        self.buffer.append(text)
        return len(text)

    def flush(self):
        pass

    def getvalue(self):
        return "".join(self.buffer)


def _assert_gbk_stream_raises_on_yen():
    """Gate that the GBK double is a faithful reproduction: writing a raw ``¥``
    (U+00A5) to it MUST raise, i.e. the exact failure the old smoke hit."""
    s = _GbkStrictIO()
    try:
        s.write("¥")
    except UnicodeEncodeError:
        return
    raise AssertionError("GBK strict stream should reject U+00A5 (repro not valid)")


def test_xinghai_display_encoding_failure_does_not_skip_run_meta(tmp_path, monkeypatch):
    """A GBK console that cannot print ``¥`` must not prevent run_meta: the fixed
    smoke replaces the un-encodable char, writes a complete run, and does NOT
    miscount the display failure as a crawl or audit failure."""
    _assert_gbk_stream_raises_on_yen()              # prove the reproduction is real
    ev = make_xinghai_event(ticket_price="¥180–1080")  # ¥180–1080
    mod, calls = _xinghai_smoke_fixture(_load_xinghai_smoke(), monkeypatch,
                                        lambda prog: [ev])

    stdout = _GbkStrictIO()
    stderr = _GbkStrictIO()
    real_out, real_err = sys.stdout, sys.stderr
    try:
        sys.stdout, sys.stderr = stdout, stderr
        code = mod.main(["--audit-dir", str(tmp_path), "--programs", "22010"])
    finally:
        sys.stdout, sys.stderr = real_out, real_err

    assert code == 0                                # display failure is not fatal
    assert calls["fetch_discovery"] >= 1            # network (header-before) ran
    files = _find_run_files(tmp_path)
    assert len(files) == 1
    result = audit_log.replay(files[0])
    assert result["status"] == "complete"           # run_meta WAS written
    assert result["meta"]["outcome"] == "ok_with_output"
    assert len(result["event_rows"]) == 1
    assert result["event_rows"][0]["event_json"]["ticket_price"] == "¥180–1080"
    # the record on disk is byte-faithful (un-encodable char kept in DATA),
    # while the *console* output replaced it instead of raising
    out_text = stdout.getvalue()
    assert "¥" not in out_text                 # ¥ not printed raw -> would've raised
    assert "DONE" in out_text
    assert "AUDIT_STATUS=OK" in out_text


def test_xinghai_safe_print_replaces_unencodable_char_without_raising():
    """Unit-level: _safe_print must never raise on an un-encodable char and must
    replace it, regardless of the target stream's declared encoding."""
    mod = _load_xinghai_smoke()
    s = _GbkStrictIO()
    mod._safe_print("price ¥ ok", file=s)      # would raise with plain print
    assert "price ? ok" in s.getvalue()             # U+00A5 -> '?', no exception
    # with an encoding that CAN represent it (utf-8) the char is preserved
    buf = io.StringIO()
    writer = type("_Utf8Stream", (), {"encoding": "utf-8",
                                      "write": lambda self, t: buf.write(t),
                                      "flush": lambda self: None})()
    mod._safe_print("¥", file=writer)
    assert "¥" in buf.getvalue()


def test_wu_event_write_failure_keeps_outcome_and_exits_nonzero(tmp_path, monkeypatch):
    real_append = audit_log.RunHandle.append_event
    calls = {"n": 0}

    def fail_first_append(self, event, observed_at):
        calls["n"] += 1
        if calls["n"] == 1:
            self.audit_errors += 1
            raise OSError("event write failed")
        return real_append(self, event, observed_at)

    monkeypatch.setattr(audit_log.RunHandle, "append_event", fail_first_append)
    ev1 = make_wu_event(event_id="w-1")
    ev2 = make_wu_event(event_id="w-2")
    mod, _ = _wu_smoke_fixture(_load_wu_smoke(), monkeypatch, lambda: [ev1, ev2])
    code, out, err = _run_smoke(mod.main, ["--audit-dir", str(tmp_path), "--today",
                                           "2026-01-01", "--news-ids", "1437"])
    assert code == 1                                # audit failure -> non-zero
    assert "AUDIT_STATUS=FAILED" in err
    files = _find_run_files(tmp_path)
    result = audit_log.replay(files[0])
    assert result["meta"]["outcome"] == "ok_with_output"
    assert len(result["event_rows"]) == 1           # only the surviving event on disk


# ---------------------------------------------------------------------------
# V1.6-B2: Frozen Core 7/7 SHA256 regression -----------------------------------
# ---------------------------------------------------------------------------

def test_frozen_core_seven_files_sha256_unchanged():
    """V13 freeze manifest: the 7 protected files must stay byte-identical.
    Reference hashes are pinned here as a regression guard so any accidental
    edit of Frozen Core fails loudly regardless of git-less history.

    S2 package migration: these files moved to chordins_core/ and the six
    pipeline modules had exactly one import line re-pathed from flat
    (``from models...`` / ``from pipeline...``) to the ``chordins_core.*``
    namespace. models/event.py is byte-identical (hash unchanged). The other
    six hashes changed ONLY by that import-path line (the allowed "路径迁移除外")."""
    manifest = {
        "models/event.py":
            "3bed8d32c7b374e62647904f606379812c3daee70ea128345701b0a78f4b7da3",
        "pipeline/dedup.py":
            "104bbcace2aaf9e34d413a7fb12bcc69a95918da288feded2ba7554dc944af37",
        "pipeline/identity.py":
            "33445f115fe236d4fc10c1f502041066117632a45a4b6fec088e52537c8cbacd",
        "pipeline/event_diff.py":
            "d2ddcc9594cbe0f7273ec0c3bf3206855049bb393c5d74f014b8b962950b87e6",
        "pipeline/event_lifecycle.py":
            "77e837edcafed14c9ad99a3969b3d4116c3c35dd9221b1205a075961484d652d",
        "pipeline/quality_flags.py":
            "0ac4f929ab089917acb178d0f4da9af23d900c6b644e9783e4cfd3194fb98a46",
        "pipeline/validate.py":
            "6f3d6fb9131d84ca5dfed210cce4a10d73efeb546eaa801e5b4445922860bd51",
    }
    import hashlib
    base = Path(__file__).parents[1] / "chordins_core"

    def _normalize_lf(data: bytes) -> bytes:
        """Normalize line endings to LF before hashing so the frozen SHA256 is
        stable across platforms: CRLF -> LF, then any lone CR -> LF. Frozen Core
        content is identical on every platform; only the on-disk line-ending
        encoding differs, so hashing the LF-normalized bytes keeps the guard
        comparable whether the file was checked out with LF (macOS/Linux) or
        CRLF (Windows)."""
        data = data.replace(b"\r\n", b"\n")
        data = data.replace(b"\r", b"\n")
        return data

    for rel, expect in manifest.items():
        content = _normalize_lf((base / rel).read_bytes())
        digest = hashlib.sha256(content).hexdigest()
        assert digest == expect, f"{rel} drifted from frozen hash"
