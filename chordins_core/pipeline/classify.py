"""
Preliminary classification (spec §6). Rule-based only — no LLM in V1.
Classifies per-Event on the actual program/performer text, never per artist
(no blacklist, per spec).

Priority per spec: program > performers > format > title.
This V1 only looks at program + performer + title text (we don't have a
separate structured "format" field yet) — that's a deliberate, named
simplification, not a silent gap.

R1 (Batch 3): high-precision keyword expansion, precision-first. Adds, on top
of the original composer + form-word rules, a small curated set of classical
repertoire signals (solo instruments, vocal/choral/opera, 民乐/国乐)
and a hard NON_CLASSICAL override for 音乐剧 (musical theatre). Crucially, the
bare generic words 交响 / 交响乐 / 音乐会 / 乐团 / 音乐季 are deliberately
NOT classical signals, so "动漫交响音乐会", "游戏音乐会" or "XXX流行音乐会"
never auto-flag as CLASSICAL. Music-education context words (培训/比赛/课程/
考级...) suppress the keyword-based classical signal so "钢琴比赛" / "乐器培训"
are not promoted to CLASSICAL either.

M6 (shared-classifier minimal adjustment): 芭蕾 (ballet) and 舞剧 (dance drama)
are REMOVED from the classical form-word signal. They are a separate genre that
must NOT enter the default classical-music recommendation list, so a ballet /
dance-drama title alone now resolves to None (undetermined) rather than
CLASSICAL — never to NON_CLASSICAL (a ballet is not "non-classical" music, it is
simply a different performance genre). A ballet production that also carries
genuine classical repertoire evidence (a composer name or a precise classical
form word elsewhere) can still resolve to CLASSICAL / MIXED via that evidence,
exactly like any other event.
"""
from typing import Optional

from chordins_core.models.event import MusicScope

# Small, illustrative keyword sets. NOT exhaustive, NOT meant to be a
# taxonomy — just enough signal for the obvious majority of real programs.
# Extend as real Benchmark misses show up; don't pre-build a big ontology.

# Strong classical repertoire signal: canonical composers.
CLASSICAL_COMPOSERS = [
    "巴赫", "莫扎特", "贝多芬", "勃拉姆斯", "舒伯特", "马勒", "柴科夫斯基",
    "拉赫玛尼诺夫", "拉威尔", "德彪西", "布鲁克纳", "肖斯塔科维奇",
    "普罗科菲耶夫", "利亚多夫", "威尔第", "瓦格纳", "海顿", "肖邦",
    # Strauss family + Richard Strauss (Task E). Kept as precise full-name forms
    # (not the bare surname 施特劳斯) so an incidental 施特劳斯 mention never
    # triggers CLASSICAL on its own (#2). 约翰·施特劳斯 is a substring of
    # 小约翰·施特劳斯 / 老约翰·施特劳斯, covering those real program spellings;
    # 约瑟夫·施特劳斯 (Josef) and 理查·施特劳斯 (Richard, distinct from the
    # crossover artist 理查德·克莱德曼) are named explicitly (#3). 施特劳斯 is
    # genuinely classical, so both Johann-family and Richard are recognized.
    "约翰·施特劳斯", "约瑟夫·施特劳斯", "理查·施特劳斯",
]

# Classical repertoire *forms* (genres). These are precise musical forms, not
# bare venue/generic words. Note: 交响曲/协奏曲 are specific forms — they are
# intentionally distinct from the bare generic 交响 / 音乐会 / 乐团 which must
# NOT trigger CLASSICAL on their own.
CLASSICAL_FORM_WORDS = [
    "交响曲", "协奏曲", "室内乐", "独奏音乐会", "弦乐四重奏", "奏鸣曲",
    "钢琴三重奏", "钢琴四重奏", "钢琴五重奏", "独奏", "重奏",
    "歌剧", "声乐", "合唱", "女高音", "男高音", "女中音", "男中音", "男低音",
    # Chinese traditional music — high confidence (R1-B)
    "民乐", "国乐", "民族乐团",
]

# Solo instruments whose presence in an event title indicates a classical
# repertoire performance (R1-D). Kept separate from FORM_WORDS so the
# non-performance (education/competition) guard below can suppress them.
CLASSICAL_INSTRUMENTS = [
    "古琴", "古筝", "琵琶", "二胡", "扬琴", "三弦", "唢呐", "竹笛", "箫",
    "小提琴", "中提琴", "大提琴", "低音提琴",
    "钢琴", "管风琴", "长笛", "双簧管", "单簧管", "巴松", "大管",
    "圆号", "小号", "长号", "竖琴",
]

# Bare generic words that describe a venue/format but carry NO classical
# repertoire signal on their own. Deliberately NOT in any classical set — a
# title containing only these must stay None, not CLASSICAL (R1-E / R1-G).
# (Films/anime/games/crossovers that add only 交响/音乐会/乐团 therefore stay
# None too — R1-F.)
# 芭蕾 / 舞剧 (ballet / dance drama) now also live here (M6): a ballet title
# must NOT be promoted to CLASSICAL and must NOT be forced to NON_CLASSICAL —
# it stays None (undetermined) unless genuine classical repertoire evidence
# appears elsewhere. This set is documentation only; it is not a signal.
GENERIC_FORM_WORDS = ["交响", "交响乐", "音乐会", "乐团", "音乐季", "芭蕾", "舞剧"]

# Music-education / non-performance contexts. If present, the keyword-based
# classical signal (forms + instruments) is suppressed so "钢琴比赛",
# "乐器培训", "小提琴考级" are not promoted to CLASSICAL (R1-D precision).
EDUCATION_CONTEXT_WORDS = ["培训", "比赛", "课程", "考级", "招生", "教程", "讲座"]

# Musical theatre is a hard NON_CLASSICAL override (R1-A). A composer name
# (莫扎特音乐剧, 贝多芬音乐剧) must NOT override this.
MUSICAL_WORDS = ["音乐剧"]

# Non-classical genre/pop signals. 爵士/摇滚/民谣 etc. are genre-level (not an
# artist blacklist): a "爵士五重奏" or "摇滚演唱会" must not be pigeonholed as
# CLASSICAL just because "重奏"/"小号" (mandated R1-D keywords) appear. When a
# classical keyword coexists with one of these the result is MIXED, not CLASSICAL.
NON_CLASSICAL_WORDS = [
    "演唱会", "金曲", "流行", "串烧", "个人演唱会",
    "爵士", "摇滚", "民谣", "蓝调", "说唱", "嘻哈", "电音",
]


def classify(program_text: str, performer_text: str = "", title_text: str = "") -> Optional[str]:
    combined = f"{program_text} {performer_text} {title_text}"

    # R1-A: musical theatre (音乐剧) is always NON_CLASSICAL, even when a
    # classical composer name appears in the same title ("莫扎特音乐剧").
    if any(word in combined for word in MUSICAL_WORDS):
        return MusicScope.NON_CLASSICAL

    # Venue-substring guard: blank out the venue word "歌剧院" (opera house)
    # before matching "歌剧", so a concert merely *held at* an opera house is
    # not auto-classified as opera -> CLASSICAL.
    keyword_text = combined.replace("歌剧院", " ")

    has_composer = any(name in combined for name in CLASSICAL_COMPOSERS)

    # R1-D: instrument/vocal keywords are strong repertoire signals, but must
    # not classify education/competition content (钢琴比赛, 乐器培训...).
    # Education-context scan is limited to title + program only: a performer
    # name that happens to embed an education word (e.g. 阿比赛尔·捷杰耶夫
    # contains "比赛") must NOT suppress a genuine classical signal. Performers
    # still participate in every other judgment (composer / form / instrument /
    # musical / non-classical) via the combined text below.
    education_text = f"{program_text} {title_text}"
    in_education = any(word in education_text for word in EDUCATION_CONTEXT_WORDS)
    keyword_signal = any(word in keyword_text for word in CLASSICAL_FORM_WORDS) or \
        any(word in keyword_text for word in CLASSICAL_INSTRUMENTS)
    has_keyword_classical = keyword_signal and not in_education

    has_classical = has_composer or has_keyword_classical
    has_non_classical = any(word in combined for word in NON_CLASSICAL_WORDS)

    if has_classical and has_non_classical:
        return MusicScope.MIXED
    if has_classical and not has_non_classical:
        return MusicScope.CLASSICAL
    if has_non_classical and not has_classical:
        return MusicScope.NON_CLASSICAL

    # Neither signal fired -> don't guess (spec §6 "不确定 不要猜").
    # Bare generic words (交响/音乐会/乐团/音乐季) never reach CLASSICAL here.
    return None
