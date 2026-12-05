"""
RawCandidate — one per discovered "project" page, before session-split.
Purpose (spec §12): keep everything the parser saw so a bad parse can be
re-processed later without re-fetching the page.
"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class RawCandidate:
    candidate_id: Optional[str] = None
    source: str = ""
    source_url: str = ""
    discovered_at: Optional[str] = None

    raw_title: Optional[str] = None
    raw_date_text: Optional[str] = None       # e.g. "2026/09/16 - 2026/09/18"
    raw_venue_text: Optional[str] = None
    raw_performer_text: Optional[str] = None
    raw_program_text: Optional[str] = None
    raw_price_text: Optional[str] = None
    raw_ticket_status: Optional[str] = None

    raw_page_content: str = ""                # full fetched content, verbatim
