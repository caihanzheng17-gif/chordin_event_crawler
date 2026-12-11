"""M4-S5-S1-RUN one-time driver: invoke frozen publish() seam into isolated root.

NOT business code. This is a transient read-only driver that only calls the
frozen publish_m4_s3_current.publish(inputs, root=<isolated_root>) function
seam (root is an existing frozen parameter). It does not modify any frozen
object, does not touch the network, and writes nothing outside <isolated_root>.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / "scripts"))
import publish_m4_s3_current as pub

ISOLATED = Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / "m4_s5_s1_root_sIVxcE"
IN = Path.home() / "Documents" / "Chordins" / "chordin_event_crawler" / ".m4_s3_s4_joint_validation_20261117" / "input"

# The five VERIFIED REAL_RUNTIME NDJSON inputs, source/evidence_level preserved
# from the joint-validation manifest (design §3.1).
inputs = [
    (IN / "szyyt-e52edf8d377648918cbdf0a025abd492.ndjson", "szyyt", "REAL_RUNTIME"),
    (IN / "szyyt-fee84db60d22424abd18b174f69c69dd.ndjson", "szyyt", "REAL_RUNTIME"),
    (IN / "szso-d8e546d89f7d4b60891698c2a156d9f8.ndjson", "szso", "REAL_RUNTIME"),
    (IN / "meet-in-shanghai-89e0a5d9453a49e4a754eb2fbae8fb55.ndjson", "meet-in-shanghai", "REAL_RUNTIME"),
    (IN / "szbo-6a33e1cb2c43423c8ba0888d10b24ceb.ndjson", "szbo", "REAL_RUNTIME"),
]

for p, s, lvl in inputs:
    if not p.is_file():
        raise SystemExit(f"INPUT MISSING: {p}")

print("ISOLATED_ROOT =", ISOLATED)
ptr = pub.publish(inputs, root=ISOLATED, today=date(2026, 11, 17))
print("DELIVERY_ID =", ptr["delivery_id"])
print("POINTER =", ptr)
