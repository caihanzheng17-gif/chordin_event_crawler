#!/usr/bin/env python3
"""SnPAC 节目�?OCR 试点工具（DP Task：三场真实节目单 OCR 试点）�?
本脚本是 SnPAC ``getProgramById`` �?``programInfo`` 节目单图片做 OCR �?**隔离试点工具**，用于验�?rapidocr-onnxruntime 对中文节目单的识别质量，
为后�?Evidence Claim(P2)/Fact Assessment(P3) 证据输入评估可行性�?
架构边界（对�?DP Task 六）�?  * **不修�?* Frozen Core / 现有 Adapter / Runner / Registry / classify /
    推荐逻辑 / Event V1.1 / Evidence Claims / Fact Assessments / M4 数据�?  * 只下载图片到本地输出目录（不交给 Git）、对每张图做 OCR、把**原始**
    文本�?+ 置信度写成隔离产物（不人工润色覆盖）�?  * 绝不�?OCR 文本自动判定 CLASSICAL 或生�?VERIFIED 事实�?
依赖（可选组，非默认安装）：
  ``pip install -e .[ocr]``  �? ``pip install rapidocr-onnxruntime onnxruntime Pillow``
  （CPU 可运行，�?Tesseract，无外部 OCR 服务�?
用法
----
  python -m scripts.m7.xian.snpac_ocr_pilot 6235 PS2610130941003887  --out ._ocr_out

样本（来源：chordins_core/fixtures/snpac/hotprograms_20261216.json 中的真实节目）：
  6235  PS2610130941003887  美声的魅�?美声�?      [古典音乐会]
  6230  PS2610091447003872  2027西安新年音乐�?    [古典音乐会]
  6244  PS2610211411003910  飞天·命运(交响)        [交响]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import struct
import urllib.request
from pathlib import Path

HDRS = {
    "cmpappkey": "SXtheatre",
    "Referer": "https://www.snpac.com/",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
}
DETAIL = "https://www.snpac.com/thvendor/ticket/program/getProgramById.xhtml"


def _jget(url: str):
    req = urllib.request.Request(url, headers=HDRS)
    return json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8"))


def _download(url: str, dest: Path) -> bytes:
    req = urllib.request.Request(url, headers=HDRS)
    b = urllib.request.urlopen(req, timeout=30).read()
    dest.write_bytes(b)
    return b


def _dims(b: bytes) -> str:
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", b[16:24])
        return f"{w}x{h}"
    return "?"  # 其它格式（JPEG 等）不解析，避免引入额外依赖


def _require_ocr():
    try:
        from rapidocr_onnxruntime import RapidOCR  # noqa: F401
    except ImportError as exc:
        raise SystemExit(
            "OCR 依赖未安装：请先 `pip install -e .[ocr]` �?"
            "`pip install rapidocr-onnxruntime onnxruntime Pillow`") from exc
    return RapidOCR


def get_program_images(pid: int, code: str):
    detail = _jget(f"{DETAIL}?programId={pid}&programCode={code}")
    data = detail.get("data") or {}
    return data, re.findall(r'src="([^"]+)"', data.get("programInfo") or "")


def process_one(pid: int, code: str, name: str, outroot: Path,
                ocr_cls=None) -> None:
    """下载节目单图�?-> OCR -> �?{pid}.json + {pid}.txt 隔离产物�?""
    imgdir = outroot / "img" / str(pid)
    outdir = outroot / "out"
    imgdir.mkdir(parents=True, exist_ok=True)
    outdir.mkdir(parents=True, exist_ok=True)

    data, urls = get_program_images(pid, code)
    print(f"[{pid}] {name}: {len(urls)} programInfo 图片")

    images = []
    for i, u in enumerate(urls, 1):
        ext = Path(u.split("?")[0]).suffix or ".png"
        fp = imgdir / f"{pid}_{i:02d}{ext}"
        b = fp.read_bytes() if fp.exists() else _download(u, fp)
        images.append({"idx": i, "url": u, "file": fp.name, "bytes": len(b),
                       "dims": _dims(b), "content_type": "image/" + ext.lstrip(".")})

    if ocr_cls is None:
        ocr_cls = _require_ocr()
    ocr = ocr_cls()

    pages = []
    for im in images:
        fp = imgdir / im["file"]
        result, _elapse = ocr(str(fp))
        blocks = []
        if result:
            for box, text, score in result:
                boxes = box.tolist() if hasattr(box, "tolist") else box
                blocks.append({"text": text, "score": round(float(score), 4),
                               "box": boxes})
        pages.append({"page": im["idx"], "file": im["file"], "dims": im["dims"],
                      "blocks": blocks})
        n = len(blocks)
        confs = [b["score"] for b in blocks] or [0.0]
        print(f"  page {im['idx']:02d} {im['dims']:8s} {im['bytes']:>9d}B  "
              f"{n:3d} blocks  mean={sum(confs)/len(confs):.3f}")

    record = {
        "program_id": pid, "program_code": code, "name": name,
        "official_detail": f"{DETAIL}?programId={pid}&programCode={code}",
        "cnName": data.get("cnName"), "smallCategory": data.get("smallCategory"),
        "num_images": len(images), "images": images, "ocr_pages": pages,
        "engine": "rapidocr-onnxruntime", "engine_note": "CPU",
    }
    (outdir / f"{pid}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    with (outdir / f"{pid}.txt").open("w", encoding="utf-8") as f:
        for pg in pages:
            f.write(f"===== page {pg['page']} ({pg['dims']}) =====\n")
            for blk in pg["blocks"]:
                f.write(f"[{blk['score']:.2f}] {blk['text']}\n")
    print(f"  -> {outdir.name}/{pid}.json + {pid}.txt")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pid", type=int)
    ap.add_argument("code")
    ap.add_argument("--name", default="")
    archive_root = (Path(__file__).resolve().parents[4] / "chordin_event_crawler_archive"
                    / "city_investigations" / "._snpac_ocr_pilot")
    ap.add_argument("--out", default=str(archive_root),
                    help="OCR pilot output directory in Chordins archive")
    args = ap.parse_args(argv)
    _CODE_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    outroot = Path(args.out) if os.path.isabs(args.out) else Path(_CODE_ROOT) / args.out
    process_one(args.pid, args.code, args.name, outroot)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
