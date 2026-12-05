"""
These are hand-written, clearly-synthetic fixtures used ONLY to exercise
pipeline logic (missing fields, MIXED/NON_CLASSICAL classification,
cross-source dedup, sold-out handling) that the one real NCPA page we
captured doesn't happen to illustrate.

They are not real events and must never be loaded into production storage.
Shape mirrors what a real NCPA/ticket-source raw candidate would look like.
"""

# Test 2: missing start_time (this mirrors the REAL limitation described in
# ncpa_detail_papano.txt too — NCPA's public info page never states a time;
# this fixture just isolates that one condition for a focused unit test).
MISSING_TIME_CANDIDATE = {
    "raw_title": "测试用：某交响乐团音乐会",
    "raw_date_text": "2026/11/02",
    "raw_venue_text": "国家大剧院音乐厅",
    "raw_performer_text": "某交响乐团",
    "raw_program_text": "贝多芬 第五交响曲",
    "raw_price_text": "¥100-680",
    "raw_ticket_status": "在售",
}

# Test 5: MIXED program (classical + film/pop repertoire in the same event)
MIXED_PROGRAM_CANDIDATE = {
    "raw_title": "测试用：电影音乐之夜",
    "raw_date_text": "2026/11/10 19:30",
    "raw_venue_text": "国家大剧院音乐厅",
    "raw_performer_text": "某交响乐团",
    "raw_program_text": "贝多芬第五交响曲第一乐章；星球大战组曲；流行金曲串烧",
    "raw_price_text": "¥180-580",
    "raw_ticket_status": "在售",
}

# Test 6: clearly NON_CLASSICAL
NON_CLASSICAL_CANDIDATE = {
    "raw_title": "测试用：流行歌手巡回演唱会",
    "raw_date_text": "2026/11/15 20:00",
    "raw_venue_text": "某体育馆",
    "raw_performer_text": "某流行歌手",
    "raw_program_text": "个人金曲演唱会",
    "raw_price_text": "¥380-1280",
    "raw_ticket_status": "在售",
}

# Test 3: same event surfaced from two different sources (NCPA + a ticketing
# aggregator), same city/date/time/venue/name — should collapse to one Event.
CROSS_SOURCE_A = {
    "source": "NCPA",
    "raw_title": "王健大提琴独奏音乐会",
    "raw_date_text": "2026/12/01 19:30",
    "raw_venue_text": "国家大剧院音乐厅",
    "raw_performer_text": "王健",
    "raw_program_text": "巴赫无伴奏大提琴组曲",
}
CROSS_SOURCE_B = {
    "source": "TICKET_AGGREGATOR",
    "raw_title": "王健 大提琴独奏音乐会",
    "raw_date_text": "2026-12-01 19:30",
    "raw_venue_text": "国家大剧院 · 音乐厅",
    "raw_performer_text": "王健",
    "raw_program_text": "巴赫：无伴奏大提琴组曲",
}

# Test 7: SOLD_OUT ticket must not force event_status to CLOSED
SOLD_OUT_CANDIDATE = {
    "raw_title": "测试用：售罄音乐会",
    "raw_date_text": "2026/11/20 19:30",
    "raw_venue_text": "国家大剧院音乐厅",
    "raw_performer_text": "某交响乐团",
    "raw_program_text": "勃拉姆斯第一交响曲",
    "raw_price_text": "¥100-680",
    "raw_ticket_status": "已售罄",
}
