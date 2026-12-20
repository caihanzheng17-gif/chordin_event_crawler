"""M7-NCW-Z-R 隔离 M4 验证（非正式发布）：carry-forward 当前 27 源 baseline（当前指针
20261220-020758-110836，含 whqt+njsjy+cqdjy）+ 加 wzdjy 隔离 run ndjson（28 源），跑隔离 dry-run，
不读写 M4_S3_CURRENT / 不切指针 / 不落正式数据。

今日 = 2026-12-20（真实本地日，对齐 run_wzdjy.py --today 2026-12-20）。
"""
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import run_m4_s3_recommendations as rm  # noqa: E402

BASE_DELIVERY = "20261220-020758-110836"
WZDJY_NDJSON = (ROOT / "_wzdjy_isolated/audit/"
                "wzdjy-db3b2db9dbe84c4e965163da2d4a0a52.ndjson")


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
    inputs.append((WZDJY_NDJSON, header_source(WZDJY_NDJSON), "REAL_RUNTIME"))
    return inputs


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", default="2026-12-20")
    args = ap.parse_args(argv)
    today = date.fromisoformat(args.today)
    inputs = build_inputs()
    for p, s, _lvl in inputs:
        if not p.is_file():
            raise SystemExit(f"INPUT MISSING: {s} {p}")
    assert len(inputs) == 28, f"expected 28 inputs, got {len(inputs)}"
    srcs = sorted(s for _p, s, _l in inputs)
    assert "wzdjy" in srcs, "missing wzdjy source"
    base_srcs = {i["source"] for i in
                 json.load(open(ROOT / "M4_S3_RUNS" / BASE_DELIVERY /
                                "m4_s3_manifest.json", encoding="utf-8"))["inputs"]}
    assert "wzdjy" not in base_srcs, "wzdjy already present in baseline"

    print("[preflight] inputs =", len(inputs))
    for p, s, lvl in inputs:
        print(f"  {s:16s} {lvl} {p.name}")

    out = Path(tempfile.mkdtemp(prefix="wzdjy-m4-isolated-"))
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
