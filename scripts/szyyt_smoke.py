"""Live smoke for the Shenzhen Concert Hall adapter."""

from collections import Counter
from datetime import date
import sys

sys.path.insert(0, "chordin_event_crawler")

from chordins_core.sources.szyyt import BASE_URL, SOURCE_NAME, build_event, crawl, discover, fetch, parse_detail  # noqa: E402


def main():
    import sys as _sys
    _sys.stdout.reconfigure(encoding="utf-8")
    home = fetch(BASE_URL)
    details = {}

    def fetch_detail(url):
        html = fetch(url)
        details[url] = parse_detail(html, url)
        return html

    events = crawl(home_html=home, fetcher=fetch_detail)
    print(f"SOURCE={SOURCE_NAME}")
    print(f"RAW_COUNT={len(events)}")
    print(f"UPCOMING_COUNT={len(events)}")
    print(f"CITY_COUNT={Counter(event.city for event in events)}")
    print(f"VENUE_COUNT={Counter(event.venue for event in events)}")
    print(f"CLASSICAL_COUNT={sum(event.music_scope == 'CLASSICAL' for event in events)}")
    print(f"MUSIC_SCOPE={Counter(event.music_scope for event in events)}")
    print(f"NEEDS_CHECK_COUNT={sum(event.data_status == 'NEEDS_CHECK' for event in events)}")
    print(f"TICKET_STATUS={Counter(event.ticket_status for event in events)}")
    print(f"BUY_URL_COUNT={sum(detail.buy_url is not None for detail in details.values())}")
    print(f"EVENT_STATUS={Counter(event.event_status for event in events)}")
    print(f"DISCOVERY_STATUS={'PARTIAL' if events else 'EMPTY'}")
    for event in events[:3]:
        print(event.to_dict())


if __name__ == "__main__":
    main()
