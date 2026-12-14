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


# --- Strauss family + Richard Strauss (Task E) -------------------------------
# Official 北京音乐厅 programme evidence spells Strauss as 小约翰·施特劳斯 /
# 约瑟夫·施特劳斯 (alone in the 美泉宫 01-01 concert). Precise full-name forms
# are recognized; a bare incidental 施特劳斯 mention is NOT promoted on its own.

def test_johann_strauss_full_is_classical():
    assert classify("春之声圆舞曲 小约翰·施特劳斯") == MusicScope.CLASSICAL


def test_plain_johann_strauss_is_classical():
    # 约翰·施特劳斯 is a substring of 小约翰·施特劳斯 / 老约翰·施特劳斯.
    assert classify("蓝色多瑙河 约翰·施特劳斯") == MusicScope.CLASSICAL


def test_josef_strauss_is_classical():
    assert classify("无忧无虑波尔卡 约瑟夫·施特劳斯") == MusicScope.CLASSICAL


def test_richard_strauss_is_classical():
    # Richard Strauss is classical too (distinct from crossover 理查德·克莱德曼).
    assert classify("查拉图斯特拉如是说 理查·施特劳斯") == MusicScope.CLASSICAL


def test_meiquangong_real_program_is_classical():
    # The exact official 美泉宫 01-01 programme evidence (pure Strauß repertoire).
    prog = ("祖国进行曲 小约翰·施特劳斯 / 约瑟夫·施特劳斯 "
            "春之声圆舞曲 小约翰·施特劳斯 快活波尔卡 小约翰·施特劳斯 "
            "红心皇后 约瑟夫·施特劳斯")
    assert classify(prog, title_text="音乐嘉年华·维也纳美泉宫交响乐团2027新年音乐会") \
        == MusicScope.CLASSICAL


def test_bare_strauss_mention_not_promoted():
    # No genuine classical repertoire evidence: an incidental 施特劳斯 mention
    # must NOT self-trigger CLASSICAL.
    assert classify("沙龙提及施特劳斯学派") is None


def test_clayderman_crossover_not_matched_by_richard():
    # 理查德·克莱德曼 (Richard Clayderman) is the crossover pianist — its 理查德
    # must not be confused with 理查·施特劳斯, and must not become CLASSICAL.
    assert classify("", performer_text="理查德·克莱德曼", title_text="浪漫之夜") is None


def test_strauss_musical_stays_non_classical():
    # Musical-theatre override (R1-A) beats a Strauss composer mention.
    assert classify("施特劳斯音乐剧《蝙蝠》") == MusicScope.NON_CLASSICAL
