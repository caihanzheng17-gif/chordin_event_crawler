"""
Session Split (spec §5/§15): one concrete date+time performance = one Event.
A project page describing 3 dates must yield 3 sessions, never a date range.

Kept deliberately simple: regex over a Chinese "N月N日" header pattern that
introduces each session's program block. This is what the one real NCPA page
we captured actually looks like — we're not inventing a generic parser for
formats we haven't seen yet.
"""
import re
from dataclasses import dataclass
from typing import List, Optional

# Matches headers like "9月16日安东尼奥·帕帕诺..." optionally with a time
# like "19:30" appended. Time is optional because the real NCPA page we
# fetched does not include it (see README "Real-site limitation").
SESSION_HEADER_RE = re.compile(
    r"(\d{1,2})月(\d{1,2})日(?:\s*(\d{1,2}:\d{2}))?\s*([^\n]*)"
)


@dataclass
class Session:
    month: int
    day: int
    time: Optional[str]     # "HH:MM" or None if not present in source
    title_line: str         # rest of the header line (event title for that date)
    body: str                # program text until the next session header


def split_sessions(raw_text: str) -> List[Session]:
    matches = list(SESSION_HEADER_RE.finditer(raw_text))
    sessions: List[Session] = []
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw_text)
        body = raw_text[start:end].strip()
        sessions.append(
            Session(
                month=int(m.group(1)),
                day=int(m.group(2)),
                time=m.group(3),
                title_line=m.group(4).strip().strip("*").strip(),
                body=body,
            )
        )
    return sessions
