"""M7-CDC-H 隔离 M4 验证（非正式发布）：carry-forward 当前 29 源 baseline（当前指针
20261220-083045-579264）+ 加 cdcsyyt 隔离 run ndjson（30 源），跑隔离 dry-run，
不读写 M4_S3_CURRENT / 不切指针 / 不落正式数据。

今日 = 2026-12-21（真实本地日，对齐 run_cdcsyyt.py --today 2026-12-21）。
"""
import argparse
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m4_s3_recommendations as rm  # noqa: E402

BASE_DELIVERY = "20261220-083045-579264"
CDC_NDJSON = next((ROOT / "_m7_cdcsyyt_isolated_20261221" / "audit").glob("cdcsyyt-*.ndjson"))


def header_source(path: Path) -> str:
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if rec.get("type") in ("run_header", "run_meta"):
                src = rec.get("source")
                if src:
                    return src
    raise SystemExit(f"no header source found in {path}")


def build_inputs() -> list:
    manifest = json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                              "m4_s3_manifest.json", encoding="utf-8"))
    inputs = []
    for i in manifest["inputs"]:
        fname = Path(i["path"]).name
        p = ROOT / "M4_S3_RUNS" / BASE_DELIVERY / "inputs" / fname
        inputs.append((p, i["source"], i["evidence_level"]))
    inputs.append((CDC_NDJSON, header_source(CDC_NDJSON), "REAL_RUNTIME"))
    return inputs


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", default="2026-12-21")
    args = ap.parse_args(argv)
    today = date.fromisoformat(args.today)
    inputs = build_inputs()
    for p, s, _lvl in inputs:
        if not p.is_file():
            raise SystemExit(f"INPUT MISSING: {s} {p}")
    assert len(inputs) == 30, f"expected 30 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "cdcsyyt" in srcs, "missing cdcsyyt source"
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "cdcsyyt" not in base_srcs, "cdcsyyt already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    out = Path(tempfile.mkdtemp(prefix="cdcsyyt-m4-isolated-"))
    man = rm.run(inputs, out, today)
    print("\n[isolated manifest summary]")
    print(json.dumps({k: man[k] for k in
                      ["counts", "status_counts", "on_sale_subset_count",
                       "run_id_conflicts", "cross_source_fid_groups"]},
                     ensure_ascii=False, indent=2))
    print("[isolated archive dir (NOT official M4_S3_RUNS)]:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
