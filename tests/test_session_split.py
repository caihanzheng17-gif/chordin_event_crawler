import os
from chordins_core.pipeline.session_split import split_sessions

FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "..", "chordins_core", "fixtures", "ncpa_detail_papano.txt")


def test_three_sessions_from_real_ncpa_page():
    with open(FIXTURE_PATH, encoding="utf-8") as f:
        content = f.read()

    sessions = split_sessions(content)
    assert len(sessions) == 3

    dates = [(s.month, s.day) for s in sessions]
    assert dates == [(9, 16), (9, 17), (9, 18)]

    # Real page has no explicit time — this must surface as None, not guessed.
    assert all(s.time is None for s in sessions)

    # Programs differ per session (sanity check we split, not just repeated the block).
    assert "布鲁克纳" in sessions[0].body
    assert "肖斯塔科维奇" in sessions[1].body
    assert "柴科夫斯基" in sessions[2].body
