"""Offline Data Quality report for the Event Crawler (V1.2).

Pure, no-network entry point into `pipeline.quality`. It reads a JSON dump of
Event objects (each a flat dict of the frozen 20-field schema, as produced by
`Event.to_dict()`) and writes the DERIVED quality report — it never modifies
the input events and never adds fields to the schema.

Usage (from the repo root, i.e. parent of chordin_event_crawler/):
    python scripts/quality_report.py [events.json] [--json]

  * events.json  optional path to an array of Event dicts. Omit (or pass
                 `--sample`) to generate a small built-in synthetic dataset so
                 the report can be demoed with zero inputs and zero network.
  * --sample     force the built-in sample dataset (ignores the path).
  * --json       print only the machine-readable JSON report (default prints a
                 human-readable summary + JSON).
"""
import argparse
import json
import os
import sys

# Make the package importable when run from the repo root (mirrors the other
# scripts/*.py convention).
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from chordins_core.models.event import Event, DataStatus, MusicScope, TicketStatus, EventStatus  # noqa: E402
from chordins_core.pipeline import quality  # noqa: E402

ISSUE_LABELS = {
    "missing_date": "缺日期",
    "missing_time": "缺时间",
    "time_tba": "时间为待公布/非具体值",
    "missing_city": "缺城市",
    "missing_venue": "缺场馆",
    "missing_title": "缺标题",
    "music_scope_undetermined": "music_scope 未确定",
    "ticket_unknown": "ticket_status UNKNOWN",
    "missing_source": "缺 source",
    "missing_source_url": "缺 source_url",
    "cancelled_but_tickets_on_sale": "组合风险: 已取消但仍在售票",
    "postponed_but_tickets_on_sale": "组合风险: 已延期但仍在售票",
    "cancelled_but_verified": "组合风险: 已取消却标记 VERIFIED",
}


def build_sample_events():
    """A small deterministic, clearly-synthetic dataset covering every fixture
    the spec asks for (complete VERIFIED, missing-time, missing-city,
    undetermined scope, ticket-UNKNOWN-but-VERIFIED) plus coverage state."""
    def ev(**kw):
        base = dict(
            event_id="sample-1", event_name="贝多芬第五交响曲音乐会",
            music_scope=MusicScope.CLASSICAL, event_date="2026-09-16",
            start_time="19:30", city="上海", venue="上海音乐厅", venue_hall=None,
            performers="某交响乐团", conductor=None, soloists=None,
            program="贝多芬第五交响曲", ticket_price="¥100-380",
            ticket_status=TicketStatus.ON_SALE, event_status=EventStatus.NORMAL,
            data_status=DataStatus.VERIFIED, source="SRC_A",
            source_url="https://example.test/a", last_updated="2026-09-19T00:00:00+00:00",
        )
        base.update(kw)
        return Event(**base)

    return [
        ev(),  # complete VERIFIED
        ev(event_id="sample-2", event_name="某交响乐团音乐会", source="SRC_A",
           data_status=DataStatus.NEEDS_CHECK, music_scope=MusicScope.MIXED,
           start_time=None),  # missing time
        ev(event_id="sample-3", event_name="某流行歌手演唱会", source="SRC_B",
           data_status=DataStatus.NEEDS_CHECK, music_scope=MusicScope.NON_CLASSICAL,
           city=None),  # missing city
        ev(event_id="sample-4", event_name="未命名曲目演出", source="SRC_B",
           data_status=DataStatus.NEEDS_CHECK, music_scope=None),  # undetermined scope
        ev(event_id="sample-5", event_name="待定时间音乐会", source="SRC_B",
           data_status=DataStatus.VERIFIED, ticket_status=TicketStatus.UNKNOWN,
           start_time="待公布"),  # TBA time + unknown ticket, still VERIFIED
        ev(event_id="sample-6", event_name="已取消音乐会", source="SRC_A",
           data_status=DataStatus.REJECTED, event_status=EventStatus.CANCELLED,
           ticket_status=TicketStatus.ON_SALE),  # cancelled + on sale (risk)
        ev(event_id="sample-7", event_name="历史场次", source="SRC_A",
           data_status=DataStatus.ARCHIVED, event_date=None),  # archived, no date
    ]


def load_events(path):
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)
    return [Event(**row) if isinstance(row, dict) else row for row in rows]


def render_human(report):
    lines = []
    lines.append(f"数据质量报告 (派生层, 不改变 Event schema / data_status)")
    lines.append(f"总事件数: {report['total']}")
    lines.append("")
    lines.append("按 data_status:")
    for k, v in report["data_status"].items():
        lines.append(f"  {k:12s} {v}")
    lines.append("")
    lines.append("按 music_scope:")
    for k, v in report["music_scope"].items():
        label = "None(未确定)" if k == "None" else k
        lines.append(f"  {label:14s} {v}")
    lines.append("")
    lines.append("按来源 (count / verified / verified_ratio):")
    for src, s in report["sources"].items():
        ratio = f"{s['verified_ratio']:.2%}" if s["verified_ratio"] is not None else "n/a"
        lines.append(f"  {src:12s} count={s['count']:<4d} verified={s['verified']:<4d} ratio={ratio}")
    lines.append("")
    lines.append("各来源 NEEDS_CHECK 原因分布:")
    for src, s in report["sources"].items():
        reasons = s["needs_check_reasons"]
        if not reasons:
            continue
        lines.append(f"  {src}:")
        for reason, count in sorted(reasons.items(), key=lambda x: -x[1]):
            label = ISSUE_LABELS.get(reason, reason)
            lines.append(f"      {label} ({reason}): {count}")
    lines.append("")
    lines.append("全量 issue 频次:")
    for reason, count in sorted(report["issue_totals"].items(), key=lambda x: -x[1]):
        label = ISSUE_LABELS.get(reason, reason)
        lines.append(f"  {label} ({reason}): {count}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="Offline Event Data Quality report")
    ap.add_argument("path", nargs="?", default=None, help="JSON array of Event dicts")
    ap.add_argument("--sample", action="store_true", help="use the built-in sample dataset")
    ap.add_argument("--json", action="store_true", help="print only machine-readable JSON")
    args = ap.parse_args()

    if args.sample or not args.path:
        events = build_sample_events()
    else:
        events = load_events(args.path)

    report = quality.summarize(events)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_human(report))
        print("\n--- machine-readable JSON ---")
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
