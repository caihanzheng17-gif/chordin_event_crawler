import os
from chordins_core.sources.ncpa import discover_projects, parse_detail_to_raw_candidates, DiscoveredProject

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "chordins_core", "fixtures")

# A real (trimmed) excerpt of the chncpa.org homepage listing rows we fetched.
REAL_LISTING_EXCERPT = """
  3. [![](https://www.chncpa.org/ycxm/202607/P020260806588852759866.jpg)](https://www.chncpa.org/ycxm/202607/t20260717_291981.html)
    ###### [安东尼奥·帕帕诺与伦敦交响乐团音乐会](https://www.chncpa.org/ycxm/202607/t20260710_291573.html)
        2026/09/16 - 2026/09/18
"""


def test_discover_parses_real_listing_row():
    projects = discover_projects(REAL_LISTING_EXCERPT)
    assert len(projects) == 1
    p = projects[0]
    assert p.title == "安东尼奥·帕帕诺与伦敦交响乐团音乐会"
    assert p.url == "https://www.chncpa.org/ycxm/202607/t20260710_291573.html"
    assert p.date_from == "2026/09/16"
    assert p.date_to == "2026/09/18"


def test_parse_detail_preserves_raw_page_content():
    with open(os.path.join(FIXTURE_DIR, "ncpa_detail_papano.txt"), encoding="utf-8") as f:
        detail_content = f.read()

    project = DiscoveredProject(
        title="安东尼奥·帕帕诺与伦敦交响乐团音乐会",
        url="https://www.chncpa.org/ycxm/202607/t20260710_291573.html",
        date_from="2026/09/16",
        date_to="2026/09/18",
    )
    candidates = parse_detail_to_raw_candidates(project, detail_content, discovered_at="2026-09-12T00:00:00Z")

    assert len(candidates) == 3
    for c in candidates:
        # Test 8: original page text must still be traceable on every candidate.
        assert c.raw_page_content == detail_content
        assert c.source_url == project.url
        assert c.raw_date_text is not None
