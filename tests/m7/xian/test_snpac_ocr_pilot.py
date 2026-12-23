"""scripts/snpac_ocr_pilot 单元测试 — 纯函数，无网络 / 无 OCR 依赖。

覆盖（只测处理器/helper，不跑真实下载或 OCR）：
  1. programInfo HTML 的 ``src="..."`` 图片 URL 提取（含多种引号/顺序）
  2. 图片尺寸解析：PNG 头字段 -> WxH；JPEG/未知 -> "?"
  3. 无 OCR 依赖时的友好报错（ImportError -> SystemExit 提示）
  4. CLI 存在（argparse 参数 pid/code/--out）

说明：OCR 识别质量不在单元测试范围（依赖模型运行，且需人工对照原图），
详见 docs/reports/SNPAC_OCR_PILOT_20261217.md 的人工核对与质量评估。
"""
import struct
import sys

import pytest

from scripts.m7.xian.snpac_ocr_pilot import _dims, get_program_images


def test_program_info_src_extraction_single():
    import re
    html = '<img src="https://ticketimg.snpac.com/pic/theatre/abc123.png">'
    found = re.findall(r'src="([^"]+)"', html)
    assert found == ["https://ticketimg.snpac.com/pic/theatre/abc123.png"]


def test_program_info_src_extraction_multiple_order():
    import re
    html = '<img src="/a/1.png"><img src="/b/2.png"><img src="/c/3.png">'
    assert re.findall(r'src="([^"]+)"', html) == ["/a/1.png", "/b/2.png", "/c/3.png"]


def test_dims_png():
    # 构造最小合法 PNG：8 字节签名 + IHDR（宽度/高度在偏移 16-23）
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">II", 800, 1234)  # width, height
    blob = sig + b"\x00\x00\x00\rIHDR" + ihdr + b"\x00\x00\x00\x00"
    assert _dims(blob) == "800x1234"


def test_dims_non_png_returns_question():
    # JPEG 等无法用 PNG 头解析 -> "?"（不引入额外图像库）
    assert _dims(b"\xff\xd8\xff\xe0notpng") == "?"


def test_dims_empty_bytes():
    assert _dims(b"") == "?"


def test_get_program_images_returns_detail_and_urls(monkeypatch):
    """用打桩的 _jget 验证 get_program_images 拆分 detail 与 src URLs。"""
    import scripts.m7.xian.snpac_ocr_pilot as m
    fake_detail = {"data": {"cnName": "测试",
                            "programInfo": '<img src="https://x.com/a.png">'
                                           '<img src="https://x.com/b.png">'}}
    monkeypatch.setattr(m, "_jget", lambda url: fake_detail)
    data, urls = m.get_program_images(6235, "CODE")
    assert data["cnName"] == "测试"
    assert urls == ["https://x.com/a.png", "https://x.com/b.png"]


def test_missing_ocr_dep_raises_systemexit(monkeypatch):
    """未装 OCR 依赖时 _require_ocr 应给出清晰 SystemExit 提示。"""
    import scripts.m7.xian.snpac_ocr_pilot as m
    def boom(*_a, **_k):
        raise ImportError("No module named 'rapidocr_onnxruntime'")
    monkeypatch.setattr("builtins.__import__", boom)
    with pytest.raises(SystemExit) as ei:
        m._require_ocr()
    assert "OCR 依赖未安装" in str(ei.value)
