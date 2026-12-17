"""DP task regression: performer姓名内嵌教育词不得误触发教育上下文过滤。

根因：`classify` 旧逻辑对 `in_education` 扫描 `program+performer+title` 的并集，
导致演奏者姓名「阿比赛尔·捷杰耶夫」内嵌的子串「比赛」命中 EDUCATION_CONTEXT_WORDS，
抑制了曲目段「歌剧」（CLASSICAL_FORM_WORDS）的古典信号，最终误判为 None。

修复：教育上下文扫描范围限定为 title + program；performers 不再参与教育判断，
但仍保留在 composer / form / instrument / musical / non-classical 等其他判断中。
"""
from chordins_core.models.event import MusicScope
from chordins_core.pipeline.classify import classify


# --- 真实「俄罗斯的虹光」输入恢复 CLASSICAL -----------------------------------
def test_xmpo_rainbow_with_embedded_competition_performer_is_classical():
    # 真实 xmpo 输入：曲目「歌剧《鲁斯兰与柳德米拉》序曲」含歌剧（古典形式词），
    # 演奏者「阿比赛尔·捷杰耶夫」内嵌「比赛」，旧逻辑误判 None，修复后应 CLASSICAL。
    program = "歌剧《鲁斯兰与柳德米拉》序曲 米哈伊尔·格林卡"
    performer = "指挥 尤里·杰米多维奇；钢琴 阿比赛尔·捷杰耶夫"
    title = "厦门爱乐乐团音乐季音乐会“俄罗斯的虹光”"
    assert classify(program, performer, title) == MusicScope.CLASSICAL


def test_same_input_without_performers_is_classical():
    program = "歌剧《鲁斯兰与柳德米拉》序曲 米哈伊尔·格林卡"
    title = "厦门爱乐乐团音乐季音乐会“俄罗斯的虹光”"
    assert classify(program, "", title) == MusicScope.CLASSICAL


# --- 教育词出现在 performers，但 title/program 不含教育语境 --------------------
def test_education_word_in_performers_alone_does_not_suppress():
    # 曲目段含古典信号（歌剧），performers 含「比赛」，但 title/program 无教育语境
    # -> 不得因 performers 触发教育过滤，应 CLASSICAL。
    program = "歌剧《费加罗的婚礼》序曲 莫扎特"
    performer = "钢琴 阿比赛尔·捷杰耶夫"   # 内嵌「比赛」但仅仅指人名
    title = "协奏曲之夜"
    assert classify(program, performer, title) == MusicScope.CLASSICAL


def test_education_word_in_performers_only_still_classical_no_composer_needed():
    # performers 内嵌教育词，title/program 用古典形式词（协奏曲）——不被抑制。
    assert classify("第三钢琴协奏曲", "独奏 阿比赛尔·捷杰耶夫", "音乐会") \
        == MusicScope.CLASSICAL


# --- 真正教育/培训/比赛语境（title/program）仍按原规则过滤 ---------------------
def test_real_education_in_title_still_filtered():
    assert classify("2026钢琴比赛") is None
    assert classify("小提琴培训课程") is None
    assert classify("钢琴考级大赛") is None


def test_real_education_in_program_still_filtered():
    # 教育语境出现在 program/曲目段（而非 performers）—— 古典信号仍被抑制。
    program = "乐器培训 钢琴练习曲"
    assert classify(program) is None
    assert classify("招生 小提琴课程") is None


def test_education_in_title_with_classical_form_still_filtered():
    # title 明确教育语境即使带古典形式词也被抑制（原规则不变）。
    assert classify("钢琴独奏比赛", "", "2027钢琴比赛") is None


# --- 既有分类语义不受影响 -----------------------------------------------------
def test_existing_cases_still_hold():
    assert classify("贝多芬第五交响曲") == MusicScope.CLASSICAL
    assert classify("神秘之夜特别演出") is None
    assert classify("摇滚演唱会") == MusicScope.NON_CLASSICAL
    assert classify("施特劳斯音乐剧《蝙蝠》") == MusicScope.NON_CLASSICAL
    assert classify("", "郎朗 贝多芬", "钢琴音乐会") == MusicScope.CLASSICAL


def test_performers_still_contribute_composer_signal():
    # performers 内的古典作曲家仍参与判定（保留 performers 其他既有作用）。
    assert classify("某某之夜", "勃拉姆斯 第一交响曲", "某某之夜") \
        == MusicScope.CLASSICAL


def test_empty_returns_none():
    assert classify("", "", "") is None
