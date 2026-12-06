"""
Classification boundary regression tests (task asset expansion).

Records pipeline/classify.py's current rule-based behavior. The priority
docstring claims program > performer > format > title, but the V1
implementation simply concatenates (program + performer + title) and tests
the union — so a classical word in ANY slot wins, and a non-classical word in
ANY slot flips MIXED. These tests document that, not re-litigate it.
"""
from chordins_core.models.event import MusicScope
from chordins_core.pipeline.classify import classify


# --- Clear classical --------------------------------------------------------

def test_pure_symphony_is_classical():
    assert classify("贝多芬第五交响曲") == MusicScope.CLASSICAL


def test_piano_recital_is_classical():
    assert classify("钢琴独奏 肖邦 夜曲 独奏音乐会") == MusicScope.CLASSICAL


def test_opera_is_classical():
    assert classify("威尔第 茶花女 歌剧") == MusicScope.CLASSICAL


# --- Signals that do NOT currently fire --------------------------------------

def test_ballet_swan_lake_is_undetermined():
    # M6: 芭蕾 / 舞剧 were removed from the classical form-word signal. A ballet
    # title alone must NOT enter the default classical recommendation list, so
    # "芭蕾舞剧 天鹅湖" resolves to None (undetermined), never NON_CLASSICAL.
    assert classify("芭蕾舞剧 天鹅湖") is None


def test_musical_is_non_classical():
    # R1-A: 音乐剧 (musical theatre) is always NON_CLASSICAL, never CLASSICAL —
    # even though "悲惨世界" is a well-known work, it is not classical repertoire.
    assert classify("音乐剧 悲惨世界") == MusicScope.NON_CLASSICAL


def test_film_score_symphony_returns_none():
    # "星球大战""电影配乐" are not in the keyword sets -> None.
    assert classify("电影配乐交响音乐会 星球大战") is None


def test_new_year_concert_returns_none():
    # "新年音乐会" alone carries no classical signal -> None.
    assert classify("新年音乐会") is None


# --- Mixed / crossover -------------------------------------------------------

def test_pop_singer_with_symphony_orchestra_is_non_classical():
    # "演唱会" fires NON_CLASSICAL; "交响乐团" is not a classical signal word
    # (only "交响曲/协奏曲/..." are) -> NON_CLASSICAL, not MIXED.
    assert classify("流行歌手演唱会 与交响乐团 金曲") == MusicScope.NON_CLASSICAL


def test_crossover_concert_is_mixed():
    assert classify("跨界音乐会 流行金曲 贝多芬") == MusicScope.MIXED


def test_title_classical_program_pop_is_mixed():
    # Spec priority says program should beat title, but V1 concatenates all
    # slots and the union sees both a classical title word and a pop program
    # word -> MIXED. This documents the current (spec-divergent) behavior.
    assert classify("流行金曲串烧", title_text="贝多芬之夜") == MusicScope.MIXED


def test_title_classical_program_pop_word_makes_mixed():
    # A single "流行" token in the program text is enough to fire the
    # non-classical signal; combined with a classical title word -> MIXED.
    assert classify("一些流行歌", title_text="贝多芬之夜", performer_text="某乐团") == MusicScope.MIXED


def test_performer_slot_carrying_classical_signal_counts():
    # Classical composer in the performer slot is enough, because V1
    # concatenates all three slots.
    assert classify("", performer_text="郎朗 贝多芬", title_text="钢琴音乐会") == MusicScope.CLASSICAL


# --- Priority / title-not-obvious -------------------------------------------

def test_vague_title_with_classical_program_is_classical():
    # Title gives no signal, but program carries 莫扎特 -> CLASSICAL.
    assert classify("诸神之黄昏", title_text="诸神之黄昏", performer_text="莫扎特 第四十交响曲") == MusicScope.CLASSICAL


def test_vague_title_with_beethoven_program_is_classical():
    assert classify("某某之夜", title_text="某某之夜", performer_text="Beethoven 贝多芬 第九交响曲") == MusicScope.CLASSICAL


def test_vague_title_with_brahms_program_is_classical():
    assert classify("某某之夜", title_text="某某之夜", performer_text="勃拉姆斯 第一交响曲") == MusicScope.CLASSICAL


def test_all_empty_returns_none():
    assert classify("", "", "") is None


# --- M6 shared-classifier regression cases -----------------------------------
# Authorized M6 adjustment: 芭蕾/舞剧 no longer self-trigger CLASSICAL; ballet
# events that carry no genuine classical repertoire evidence are None. New-year
# concerts keep the existing gate — generic 新年/音乐会 words never self-flag;
# only real classical evidence promotes them.

def test_swan_lake_ballet_is_undetermined():
    assert classify("俄罗斯古典芭蕾《天鹅湖》") is None


def test_bayadere_ballet_is_undetermined():
    assert classify("芭蕾舞剧《舞姬》") is None


def test_new_year_symphony_with_beethoven_evidence_is_classical():
    # New-year title + genuine classical repertoire evidence -> CLASSICAL (M6
    # product decision: with 交响/古典曲目 evidence, a new-year concert is in).
    assert classify("新年交响音乐会", performer_text="贝多芬 第五交响曲") == MusicScope.CLASSICAL


def test_new_year_symphony_title_alone_is_undetermined():
    # Bare generic new-year + symphony words are not evidence -> None, never
    # CLASSICAL (decision 3: no title-泛词 auto-flag).
    assert classify("新年交响音乐会") is None


def test_plain_new_year_gala_is_undetermined():
    assert classify("普通新年晚会") is None


def test_insufficient_evidence_comprehensive_show_is_undetermined():
    assert classify("综合演出") is None


def test_plain_symphony_repertoire_is_classical():
    assert classify("贝多芬第五交响曲") == MusicScope.CLASSICAL


def test_piano_recital_with_classical_evidence_is_classical():
    assert classify("钢琴独奏音乐会", performer_text="肖邦 夜曲") == MusicScope.CLASSICAL
