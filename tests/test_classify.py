from chordins_core.models.event import MusicScope
from chordins_core.pipeline.classify import classify
from chordins_core.fixtures.synthetic_cases import (
    MIXED_PROGRAM_CANDIDATE, NON_CLASSICAL_CANDIDATE,
)


def test_beethoven_symphony_is_classical():
    assert classify("贝多芬第五交响曲") == MusicScope.CLASSICAL


def test_real_ncpa_papano_program_is_classical():
    program = "第三钢琴协奏曲 贝多芬 曲 第五交响曲 肖斯塔科维奇 曲"
    assert classify(program) == MusicScope.CLASSICAL


def test_mixed_program():
    c = MIXED_PROGRAM_CANDIDATE
    assert classify(c["raw_program_text"]) == MusicScope.MIXED


def test_non_classical_pop_concert():
    c = NON_CLASSICAL_CANDIDATE
    assert classify(c["raw_program_text"]) == MusicScope.NON_CLASSICAL


def test_unclear_program_does_not_guess():
    assert classify("神秘之夜特别演出") is None
