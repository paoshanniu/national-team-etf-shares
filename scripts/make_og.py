#!/usr/bin/env python3
"""Render the 1200x630 social cover for the national-team ETF dashboard."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "og-cover.png"
W, H = 1200, 630
SERIF = r"C:\Windows\Fonts\NotoSerifSC-VF.ttf"
SANS = r"C:\Windows\Fonts\NotoSansSC-VF.ttf"


@lru_cache(None)
def font(path: str, size: int, weight: str) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(path, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def text(draw: ImageDraw.ImageDraw, xy, s: str, *, path=SANS, size=24, weight="Regular", fill="#f5eedf", anchor="la", spacing=4):
    if spacing:
        # Light manual tracking for small caps labels.
        x, y = xy
        for ch in s:
            draw.text((x, y), ch, font=font(path, size, weight), fill=fill, anchor=anchor)
            x += draw.textlength(ch, font=font(path, size, weight)) + spacing
        return x
    draw.text(xy, s, font=font(path, size, weight), fill=fill, anchor=anchor)
    return draw.textlength(s, font=font(path, size, weight))


def main() -> None:
    # Deep teal gradient with a warm glow top-right and a quieter teal glow bottom-left.
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    u = xx / W
    v = yy / H
    c1 = np.array([7, 28, 40], dtype=np.float32)
    c2 = np.array([12, 52, 64], dtype=np.float32)
    t = np.clip(0.62 * u + 0.45 * v, 0, 1)[..., None]
    arr = c1 * (1 - t) + c2 * t
    glow = np.exp(-(((xx - 1000) / 410) ** 2 + ((yy - 70) / 300) ** 2))[..., None]
    arr = arr + glow * np.array([122, 92, 42], dtype=np.float32)
    glow2 = np.exp(-(((xx - 50) / 360) ** 2 + ((yy - 590) / 300) ** 2))[..., None]
    arr = arr + glow2 * np.array([0, 46, 50], dtype=np.float32)
    img = Image.fromarray(np.uint8(np.clip(arr, 0, 255)), "RGB").convert("RGBA")

    # Subtle grid on the right half.
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    for gx in range(620, W + 1, 58):
        od.line([(gx, 0), (gx, H)], fill=(255, 246, 226, 9), width=1)
    for gy in range(0, H + 1, 58):
        od.line([(620, gy), (W, gy)], fill=(255, 246, 226, 9), width=1)
    # Fine editorial arcs.
    for r, a in [(280, 26), (345, 16), (430, 10)]:
        od.ellipse([(1088 - r, -72 - r), (1088 + r, -72 + r)], outline=(234, 200, 141, a), width=1)
    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    cream = "#f7efdf"
    gold = "#e2ba75"
    gold_soft = "#dfbd85"
    muted = "#a7bcb9"

    # Brand mark: gold tile with deep teal glyph.
    d = 66
    tile = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    td.rounded_rectangle([0, 0, d - 1, d - 1], radius=16, fill="#d6a653")
    # subtle top sheen
    sheen = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).rounded_rectangle([1, 1, d - 2, d // 2], radius=16, fill=(255, 241, 202, 68))
    tile = Image.alpha_composite(tile, sheen)
    td = ImageDraw.Draw(tile)
    td.text((d / 2, d / 2 + 1), "汇", font=font(SERIF, 37, "Bold"), fill="#112b36", anchor="mm")
    img.alpha_composite(tile, (84, 62))
    draw = ImageDraw.Draw(img)
    text(draw, (166, 61), "汇金观察", path=SANS, size=29, weight="Bold", fill=cream, spacing=2)
    text(draw, (167, 103), "PUBLIC DATA ATLAS", path=SANS, size=11, weight="Bold", fill="#a9bfb8", spacing=2.4)

    # Top-right tag.
    tag = "公开份额整理 · 非官方"
    tf = font(SANS, 18, "Medium")
    tw = draw.textlength(tag, font=tf)
    draw.ellipse([1200 - 84 - tw - 32, 80, 1200 - 84 - tw - 20, 92], fill="#86d3be")
    draw.text((1200 - 84, 75), tag, font=tf, fill="#cbdad5", anchor="ra")

    # Gold rule.
    draw.line([(84, 152), (1116, 152)], fill=(234, 200, 141, 84), width=1)

    # Headline block.
    text(draw, (84, 172), "国家队 · 宽基ETF份额全景", path=SERIF, size=43, weight="Bold", fill="#edc782")
    text(draw, (80, 239), "5,289.65", path=SERIF, size=150, weight="Bold", fill="#fff9ea")
    num_w = draw.textlength("5,289.65", font=font(SERIF, 150, "Bold"))
    text(draw, (80 + num_w + 24, 334), "亿份", path=SERIF, size=40, weight="Bold", fill=gold_soft)
    text(draw, (84, 440), "六类合计 · 截至 2026.12.23", path=SANS, size=29, weight="Medium", fill="#e6ede7")
    # Daily change capsule.
    pill_text = "较上日  +47.82 亿份 · +0.91%"
    pf = font(SANS, 22, "Bold")
    pw = int(draw.textlength(pill_text, font=pf))
    draw.rounded_rectangle([84, 498, 84 + pw + 44, 548], radius=25, fill="#12464f", outline="#367f82", width=1)
    draw.text((84 + 22, 510), pill_text, font=pf, fill="#b2ead8")

    # Right rail: composition snapshot.
    rx = 872
    draw.text((rx, 196), "六类构成", font=font(SANS, 17, "Bold"), fill="#c1d3cf")
    draw.text((rz := 1116, 196), "份额占比", font=font(SANS, 15, "Regular"), fill="#8fa9a7", anchor="ra")
    items = [
        ("科创50", "36.63%", "#8fa8d6"),
        ("沪深300", "28.20%", "#d6a653"),
        ("创业板", "16.82%", "#d98568"),
        ("中证1000", "8.22%", "#b59276"),
        ("上证50", "5.25%", "#67a3ae"),
        ("中证500", "4.88%", "#88bfb4"),
    ]
    for i, (name, pct, color) in enumerate(items):
        y = 239 + i * 44
        draw.ellipse([rx, y + 9, rx + 9, y + 18], fill=color)
        draw.text((rx + 20, y + 1), name, font=font(SANS, 22, "Medium"), fill="#eef3eb")
        draw.text((1116, y + 1), pct, font=font(SANS, 22, "Bold"), fill="#fff6e5", anchor="ra")
        if i < len(items) - 1:
            draw.line([(rx, y + 36), (1116, y + 36)], fill=(244, 232, 208, 22), width=1)

    # Footer.
    draw.line([(84, 574), (1116, 574)], fill=(234, 200, 141, 74), width=1)
    draw.text((84, 590), "数据来源：上交所 / 深交所 ETF 份额披露 · 2021.08—2026.12", font=font(SANS, 16, "Regular"), fill="#a9bbb7")
    draw.text((1116, 590), "仅供信息参考 · 不构成投资建议", font=font(SANS, 16, "Regular"), fill="#a9bbb7", anchor="ra")

    img.convert("RGB").save(OUT, "PNG", optimize=True)
    print(OUT, OUT.stat().st_size, img.size)


if __name__ == "__main__":
    main()
