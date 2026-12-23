#!/usr/bin/env python3
"""Curated public publication URL -> P5/P6 Discovery -> P1 ProjectLead.

No publisher login, platform crawler, Event write, or production database path
is implicit. All three SQLite paths must be supplied by the operator.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from chordins_core.pipeline import discovery_fact_claim as FC  # noqa: E402
from chordins_core.pipeline import discovery_integration as D  # noqa: E402
from chordins_core.sources.publication_project import PublicationProject  # noqa: E402


def load_publications(path: Path) -> list[PublicationProject]:
    """Validate the complete input before any database is opened."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("input must be an object with schema_version: 1")
    rows = payload.get("publications")
    if not isinstance(rows, list) or not rows:
        raise ValueError("publications must be a non-empty array")
    return [PublicationProject.from_mapping(row) for row in rows]


def to_inputs(publication: PublicationProject) -> list[D.DiscoveryInput]:
    lead = publication.to_project_lead()
    return [
        D.DiscoveryInput(
            source=record.source,
            capability_id=record.source,
            discovery_identity=record.discovery_identity,
            kind=record.kind,
            city=record.city,
            date_range=record.date_range,
            source_url=record.source_url,
            version=record.version,
            payload=lead,
            time_range=(publication.window_start, publication.window_end),
        )
        for record in publication.to_discovery_records()
    ]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path,
                        help="curated JSON publications file")
    parser.add_argument("--project-db", required=True,
                        help="explicit P1 ProjectTrackerStore SQLite path")
    parser.add_argument("--discovery-db", required=True,
                        help="explicit P6 DiscoveryIntegrationStore SQLite path")
    parser.add_argument("--evidence-db", required=True,
                        help="explicit P2/P3 evidence_claims SQLite path")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--window-id", required=True,
                        help="actual observation window identifier")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        publications = load_publications(args.input)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"input rejected: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    inputs = [item for publication in publications for item in to_inputs(publication)]
    store = D.DiscoveryIntegrationStore(args.discovery_db)
    dispatcher = D.ProjectLeadDispatcher(args.project_db)
    assessor = FC.DiscoveryFactClaimAssessor(args.evidence_db, store)
    integrator = D.DiscoveryIntegrator(
        store,
        handlers={D.CLASS_PROJECT_LEAD: dispatcher.dispatch},
        fact_processor=assessor.process,
    )
    try:
        observed_at = datetime.now().astimezone().isoformat(timespec="seconds")
        summary = integrator.submit(
            inputs, args.run_id, args.window_id, observed_at=observed_at)
        print(json.dumps({
            "summary": summary,
            "discovery_results": store.count_results(),
            "project_lead_dispatches": len([
                row for row in store.list_process(args.run_id)
                if row["business_class"] == D.CLASS_PROJECT_LEAD
                and row["status"] == D.ST_SUCCEEDED]),
            "routed_events": store.count_routed(),
            "claimed_facts": store.count_claimed_facts(),
            "pending_assessments": store.count_pending_assessments(),
            "event_writes": 0,
        }, ensure_ascii=False, indent=2))
        return 0
    finally:
        assessor.close()
        dispatcher.close()
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
