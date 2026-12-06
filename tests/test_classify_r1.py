"""
R1 (Batch 3) classification expansion tests.

Extends pipeline/classify.py's rule-based classifier with high-precision
classical signals (see classify.py R1 docstring). These tests pin the new
behavior and the precision-first guards:

  - 音乐剧 (musical theatre) -> NON_CLASSICAL, even with a composer name (R1-A)
  - 民乐/国乐/民族乐团, solo instruments, vocal/choral/opera -> CLASSICAL
  - 芭蕾/舞剧 (ballet / dance drama) -> None (undetermined), NOT CLASSICAL and NOT
    NON_CLASSICAL, unless genuine classical repertoire evidence is present (M6)
  - bare 交响/音乐会/乐团/音乐季 and film/anime/game/crossover MUST NOT auto-flag
  - education/competition contexts (钢琴比赛 / 乐器培训) must NOT be CLASSICAL
"""
from chordins_core.models.event import MusicScope
from chordins_core.pipeline.classify import classify


# --- R1-A: musical theatre ---------------------------------------------------

def test_musical_is_non_classical():
    assert classify("音乐剧 猫") == MusicScope.NON_CLASSICAL


def test_musical_show_is_non_classical():
    assert classify("音乐剧演出 《悲惨世界》") == MusicScope.NON_CLASSICAL


def test_musical_work_is_non_classical():
    assert classify("音乐剧作品精选") == MusicScope.NON_CLASSICAL


def test_mozart_musical_is_non_classical():
    # A composer name must NOT override the 音乐剧 hard boundary.
    assert classify("莫扎特音乐剧") == MusicScope.NON_CLASSICAL


def test_beethoven_musical_is_non_classical():
    assert classify("贝多芬音乐剧") == MusicScope.NON_CLASSICAL


# --- R1-B: 民乐 / 国乐 ---------------------------------------------------------

def test_guoyue_is_classical():
    assert classify("国乐盛典音乐会") == MusicScope.CLASSICAL


def test_minyue_is_classical():
    assert classify("民乐合奏《春江花月夜》") == MusicScope.CLASSICAL


def test_guoyue_orchestra_is_classical():
    assert classify("上海民族乐团音乐会") == MusicScope.CLASSICAL


def test_china_alone_is_not_classical():
    # "中国" alone must NOT force CLASSICAL (R1-B precision guard).
    assert classify("中国当代流行演唱会") == MusicScope.NON_CLASSICAL


# --- R1-C / M6: 舞剧 / 芭蕾 ---------------------------------------------------
#
# M6 shared-classifier adjustment: 芭蕾 / 舞剧 were removed from the classical
# form-word signal. A ballet / dance-drama title on its own now resolves to
# None (undetermined), NOT CLASSICAL and NOT NON_CLASSICAL. It only becomes
# CLASSICAL when genuine classical repertoire evidence (a composer or a precise
# form word) is present in the same text.

def test_ballet_swan_lake_is_undetermined():
    assert classify("芭蕾《天鹅湖》") is None


def test_dance_drama_is_undetermined():
    assert classify("舞剧《红色娘子军》") is None


def test_ballet_dance_drama_is_undetermined():
    assert classify("芭蕾舞剧 天鹅湖") is None


def test_ballet_gaugui_is_undetermined():
    assert classify("俄罗斯古典芭蕾《天鹅湖》") is None


def test_dance_drama_with_composer_evidence_is_classical():
    # Ballet title plus genuine classical repertoire evidence still resolves to
    # CLASSICAL, like any other event — the removal only stops the bare genre
    # word from self-triggering.
    assert classify("舞剧 柴科夫斯基 天鹅湖") == MusicScope.CLASSICAL


# --- R1-D: solo instrument / vocal / choral / opera --------------------------

def test_guqin_is_classical():
    assert classify("古琴独奏《高山流水》") == MusicScope.CLASSICAL


def test_pipa_is_classical():
    assert classify("琵琶协奏曲《十面埋伏》") == MusicScope.CLASSICAL


def test_erhu_is_classical():
    assert classify("二胡独奏音乐会") == MusicScope.CLASSICAL


def test_violin_solo_is_classical():
    assert classify("小提琴独奏 帕格尼尼随想曲") == MusicScope.CLASSICAL


def test_cello_is_classical():
    assert classify("柏林爱乐12把大提琴音乐会") == MusicScope.CLASSICAL


def test_piano_is_classical():
    assert classify("钢琴独奏 肖邦 夜曲") == MusicScope.CLASSICAL


def test_soprano_is_classical():
    assert classify("女高音安娜·奈瑞贝科音乐会") == MusicScope.CLASSICAL


def test_choral_is_classical():
    assert classify("合唱《欢乐颂》") == MusicScope.CLASSICAL


def test_opera_is_classical():
    assert classify("歌剧《图兰朵》") == MusicScope.CLASSICAL


def test_opera_house_venue_is_not_auto_classical():
    # "歌剧院" (opera house) contains "歌剧" but is a venue, not an opera
    # performance — a percussion concert held there must NOT be CLASSICAL
    # solely because of that substring.
    assert classify("上音歌剧院春季演出季 光影打击乐音乐会") is None
    # A jazz orchestra at an opera house is NON_CLASSICAL (jazz genre), never
    # promoted to CLASSICAL by the "歌剧院"/"乐团" substrings.
    assert classify("歌剧院爵士乐团音乐会") == MusicScope.NON_CLASSICAL


def test_genuine_opera_at_an_opera_house_still_classical():
    assert classify("上海歌剧院《图兰朵》歌剧") == MusicScope.CLASSICAL


def test_vocal_is_classical():
    assert classify("声乐专场音乐会") == MusicScope.CLASSICAL


def test_chamber_recital_forms_are_classical():
    assert classify("钢琴三重奏贝多芬") == MusicScope.CLASSICAL
    assert classify("弦乐四重奏海顿") == MusicScope.CLASSICAL


# --- R1-E / R1-G: bare generic words never auto-flag -------------------------

def test_bare_concert_never_classical():
    assert classify("音乐会") is None


def test_bare_symphony_never_classical():
    assert classify("交响") is None


def test_bare_orchestra_never_classical():
    assert classify("乐团") is None


def test_bare_season_never_classical():
    assert classify("音乐季") is None


def test_pop_concert_not_classical_via_concert_word():
    # "流行" fires NON_CLASSICAL; the bare "音乐会" word must not upgrade it to
    # CLASSICAL / MIXED.
    assert classify("XX流行音乐会") == MusicScope.NON_CLASSICAL


# --- R1-F: film / anime / game / crossover stay None -------------------------

def test_anime_symphony_none():
    # "动漫" + bare "交响" must NOT become CLASSICAL.
    assert classify("动漫交响音乐会") is None


def test_game_concert_none():
    # "游戏" + "音乐会" must NOT become CLASSICAL via the generic word.
    assert classify("游戏音乐会") is None


def test_film_score_symphony_none():
    assert classify("电影配乐交响音乐会：星球大战") is None


def test_crossover_concert_none_when_no_strong_signal():
    assert classify("跨界音乐会 流行金曲") == MusicScope.NON_CLASSICAL


def test_anime_composer_pop_none():
    # 久石让 is a film/anime composer, not in the classical composer set.
    assert classify("《坂本龙一&久石让》经典作品音乐会") is None


def test_jazz_quintet_not_classical():
    # "五重奏" contains the mandated "重奏" keyword, but a JAZZ quintet is not
    # classical — genre guard yields MIXED (classical form + jazz), not CLASSICAL.
    assert classify("国际爵士大师 五重奏音乐会") == MusicScope.MIXED


def test_rock_concert_not_classical():
    assert classify("摇滚演唱会") == MusicScope.NON_CLASSICAL


# --- R1-D precision: education / competition not classical -------------------

def test_piano_competition_not_classical():
    assert classify("2026钢琴比赛") is None


def test_instrument_training_not_classical():
    assert classify("小提琴培训课程") is None


def test_competition_with_instrument_word_not_classical():
    assert classify("钢琴考级大赛") is None


# --- Existing clear cases still hold -----------------------------------------

def test_beethoven_symphony_still_classical():
    assert classify("贝多芬第五交响曲") == MusicScope.CLASSICAL


def test_empty_returns_none():
    assert classify("", "", "") is None
