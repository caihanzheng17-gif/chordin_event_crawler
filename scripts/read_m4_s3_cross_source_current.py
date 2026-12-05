#!/usr/bin/env python3
"""M7_GZ — formal M4 read + M7 cross-source display dedup (INTEGRATION layer).

This is the **minimal integration hook** for the display-dedup capability into
the FORMAL M4 read chain. It deliberately does NOT modify the frozen formal
consumer; instead it WRAPS it:

    1. call ``read_m4_s3_current.read_current(root)``  (the formal, frozen read:
       pointer / path-safety / manifest / CSV validation -> authoritative rows)
    2. if the formal read reports an error, return that error UNCHANGED (never
       fabricate a body on a failed read; display-dedup never masks a read error)
    3. on success, locate + validate the M7 cross-source sidecar:
         * an explicit ``sidecar`` path (``--sidecar``), else
         * the conventional in-archive path
           ``<root>/M4_S3_RUNS/<delivery_id>/cross_source_matches.json``
    4. if the sidecar is present AND valid (schema ``cross_source_matches`` +
       rule_version + matches list), apply the display fold
       (``fold_m4_s3_cross_source_display.fold``) so the same concert appears
       ONCE (14 GSO×星海 duplicates -> 14 display rows, not 28);
    5. if the sidecar is absent / unreadable / invalid-schema, FALL BACK to the
       ORIGINAL rows (``rows`` == authoritative projection; ``applied=false``;
       never guess a relationship).

Result contract (on success, ``status == "OK"``):
  * ``rows``                — the DISPLAY view (deduped rows when applied;
                              original rows on fallback). A presentation
                              consumer iterates this.
  * ``counts``/``manifest`` — the AUTHORITATIVE projection counts / manifest,
                              passed through VERBATIM from the formal read
                              (``counts.rows`` may exceed ``len(rows)`` ONLY when
                              duplicates are folded; that is the intended effect
                              of display dedup).
  * ``cross_source_dedup``  — audit block: applied / rows_before / rows_after /
                              merge_groups / merged_duplicates / used_matches /
                              rule_version / sidecar_detail / sidecar_path.

Existing M4 consumers keep using ``read_m4_s3_current`` directly and are
unchanged; this wrapper is opt-in for the display path.

Guarantees (task §五): never modifies Frozen / Event / Observation / identity /
dedup / recommendation eligibility / ticket rules / F-id / P-id / adapters;
never merges/deletes an Event or Observation; never touches ``current_run.json``
or publishes. Display dedup happens ONLY through the sidecar relationships.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, Optional, Sequence

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "chordin_event_crawler"

sys.path.insert(0, str(PKG))
sys.path.insert(0, str(ROOT / "scripts"))

from read_m4_s3_current import (  # noqa: E402
    CURRENT_DIR_NAME, RUNS_DIR_NAME, read_current,
)
from fold_m4_s3_cross_source_display import (  # noqa: E402
    fold, read_sidecar,
)

_SIDECAR_NAME = "cross_source_matches.json"

_EXIT = {"OK": 0}

# Values copied verbatim from the frozen consumer for payload shape parity.
_STATUS_OK = "OK"


def resolve_sidecar_path(root: Path, delivery_id: Optional[str],
                         explicit: Optional[Path] = None) -> Optional[Path]:
    """Locate the sidecar for a delivery.

    Explicit ``--sidecar`` wins; otherwise use the conventional in-archive path
    ``<root>/M4_S3_RUNS/<delivery_id>/cross_source_matches.json``. Returns None
    when no path is available (-> fallback passthrough)."""
    if explicit is not None:
        return Path(explicit)
    if not delivery_id:
        return None
    return root / RUNS_DIR_NAME / delivery_id / _SIDECAR_NAME


def read_current_display(root: Path, sidecar: Optional[Path] = None) -> dict:
    """Formal M4 read + optional cross-source display dedup (pure; no writes).

    Args:
        root: project root (same override semantics as ``read_current``).
        sidecar: explicit sidecar path; when None, ``resolve_sidecar_path`` uses
            the conventional in-archive path.

    Returns: see module docstring for the contract. Never writes files; never
    mutates the authoritative CSV / manifest / pointer."""
    res = read_current(root)
    if res.get("status") != _STATUS_OK:
        # Propagate the formal error verbatim (never fold on a failed read;
        # display-dedup never masks a pointer/manifest/CSV error).
        res["cross_source_dedup"] = {
            "applied": False,
            "reason": "formal_read_not_ok",
            "formal_status": res.get("status"),
        }
        return res

    delivery_id = res.get("delivery_id")
    sidecar_path = resolve_sidecar_path(Path(root), delivery_id, sidecar)
    doc, serr = read_sidecar(sidecar_path)
    result = fold(res["rows"], doc, serr)

    dedup = {
        "applied": result["dedup_applied"],
        "sidecar_detail": result.get("sidecar_detail"),
        "rule_version": result.get("rule_version"),
        "sidecar_path": str(sidecar_path) if sidecar_path is not None else None,
        "rows_before": result["rows_before"],
        "rows_after": result["rows_after"],
        "merge_groups": result["merge_groups"],
        "merged_duplicates": result["merged_duplicates"],
        "used_matches": result.get("used_matches"),
    }

    return {
        "status": _STATUS_OK,
        "root": res.get("root"),
        "delivery_id": delivery_id,
        "manifest": res.get("manifest"),
        "counts": res.get("counts"),          # authoritative, verbatim
        "rows": result["rows"],               # display view
        "cross_source_dedup": dedup,
        "issues": res.get("issues", []),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Formal M4 read + M7 cross-source display dedup (READ-ONLY; "
                    "falls back to the original rows when no valid sidecar).")
    ap.add_argument("--root", default=str(ROOT),
                    help="project root (default: this repo's root)")
    ap.add_argument("--sidecar", default=None, type=Path,
                    help="explicit path to cross_source_matches.json "
                         "(default: <root>/M4_S3_RUNS/<delivery_id>/"
                         "cross_source_matches.json)")
    args = ap.parse_args(argv)
    result = read_current_display(Path(args.root), args.sidecar)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return _EXIT["OK"]


if __name__ == "__main__":
    sys.exit(main())
