"""
P1.2 — R1 classification precision fix: "巡演" is a tour/marketing token, NOT a
music-type signal.

Root cause: "巡演" sat in NON_CLASSICAL_WORDS as a genre word. Because R1
classifies on the union of (program + performer + title), a classical signal
(e.g. 钢琴独奏/四重奏) coexisting with the word "巡演" in a source's marketing
prose (e.g. the Shanghai Music Hall detail HTML) produced

    has_classical = True
    has_non_classical = True  -> MIXED

for events that are unambiguously classical. P1.2 removes "巡演" from
NON_CLASSICAL_WORDS. These tests pin the new boundary: "巡演" no longer flips a
classical event to MIXED, does not by itself signal any music type, and does not
weaken the guards for genuinely non-classical tours (which still carry a real
type signal such as 演唱会/流行/摇滚/爵士/民谣/音乐剧/金曲).
"""
from chordins_core.models.event import MusicScope
from chordins_core.pipeline.classify import classify


# --- "巡演" must not force a classical event to MIXED -------------------------

def test_xunyan_does_not_make_classical_mixed():
    assert classify("钢琴独奏 莫扎特 亚洲巡演") == MusicScope.CLASSICAL


def test_xunyan_alone_is_not_classical():
    assert classify("巡演") is None


# --- genuinely non-classical tours stay NON_CLASSICAL -------------------------

def test_pop_tour_still_non_classical():
    assert classify("流行歌手世界巡演演唱会") == MusicScope.NON_CLASSICAL


def test_musical_tour_still_non_classical():
    assert classify("音乐剧《猫》中国巡演") == MusicScope.NON_CLASSICAL


def test_rock_tour_still_non_classical():
    assert classify("摇滚乐队全国巡演演唱会") == MusicScope.NON_CLASSICAL


def test_jazz_tour_still_non_classical():
    assert classify("爵士大师亚洲巡演音乐会") == MusicScope.NON_CLASSICAL


def test_crossover_tour_still_non_classical():
    assert classify("跨界音乐巡演金曲") == MusicScope.NON_CLASSICAL


# --- anime / game tours default to undetermined (None), not classical ---------

def test_anime_tour_default_none():
    assert classify("动漫音乐巡演音乐会") is None


def test_game_tour_default_none():
    assert classify("游戏音乐巡演音乐会") is None


# --- clear classical signal unaffected by the patch ---------------------------

def test_bach_mozart_dialogue_is_classical():
    assert classify("巴赫与莫扎特跨越时代的对话") == MusicScope.CLASSICAL
