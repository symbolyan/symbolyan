"""生成棋子字形轮廓和独立 SVG。

字体只用于构建阶段，运行 GitHub Actions 时不需要下载字体。
生成结果：
    engine/glyphs.py        汉字 -> SVG path
    assets/pieces/*.svg     14 个独立棋子
"""

from __future__ import annotations

import re
import urllib.parse
import urllib.request
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
FONT_PATH = BUILD / "NotoSerifTC-subset.ttf"

GLYPH_TEXT = "帥仕相傌俥炮兵將士象馬車砲卒楚河漢界"
GLYPH_SIZE = 58.0

PIECES = [
    ("red_shuai", "帥", "#a3261e", "红帅"),
    ("red_shi", "仕", "#a3261e", "红仕"),
    ("red_xiang", "相", "#a3261e", "红相"),
    ("red_ma", "傌", "#a3261e", "红马"),
    ("red_ju", "俥", "#a3261e", "红车"),
    ("red_pao", "炮", "#a3261e", "红炮"),
    ("red_bing", "兵", "#a3261e", "红兵"),
    ("black_jiang", "將", "#241f1a", "黑将"),
    ("black_shi", "士", "#241f1a", "黑士"),
    ("black_xiang", "象", "#241f1a", "黑象"),
    ("black_ma", "馬", "#241f1a", "黑马"),
    ("black_ju", "車", "#241f1a", "黑车"),
    ("black_pao", "砲", "#241f1a", "黑炮"),
    ("black_zu", "卒", "#241f1a", "黑卒"),
]


def fetch_font() -> Path:
    if FONT_PATH.exists() and FONT_PATH.stat().st_size > 1000:
        return FONT_PATH
    BUILD.mkdir(parents=True, exist_ok=True)
    css_url = (
        "https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@600&text="
        + urllib.parse.quote(GLYPH_TEXT)
    )
    req = urllib.request.Request(css_url, headers={"User-Agent": "Mozilla/4.0"})
    css = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    match = re.search(r"url\((https://[^)]+)\)", css)
    if not match:
        raise RuntimeError("没有从 Google Fonts CSS 中找到字体地址")
    print("下载字体子集：", match.group(1))
    font_req = urllib.request.Request(match.group(1), headers={"User-Agent": "Mozilla/4.0"})
    data = urllib.request.urlopen(font_req, timeout=60).read()
    FONT_PATH.write_bytes(data)
    print("字体大小：", len(data), "bytes")
    return FONT_PATH


def glyph_path(font: TTFont, glyph_set, char: str) -> str:
    cmap = font.getBestCmap()
    if ord(char) not in cmap:
        raise RuntimeError(f"字体缺少字形：{char}")
    glyph_name = cmap[ord(char)]
    glyph = glyph_set[glyph_name]

    bounds_pen = BoundsPen(glyph_set)
    glyph.draw(bounds_pen)
    if bounds_pen.bounds is None:
        raise RuntimeError(f"字形没有轮廓：{char}")
    x_min, y_min, x_max, y_max = bounds_pen.bounds
    width = max(x_max - x_min, 1)
    height = max(y_max - y_min, 1)
    scale = GLYPH_SIZE / max(width, height)
    cx = (x_min + x_max) / 2
    cy = (y_min + y_max) / 2

    pen = SVGPathPen(glyph_set, ntos=lambda v: f"{v:.2f}")
    transform = TransformPen(
        pen,
        (scale, 0, 0, -scale, -cx * scale, cy * scale),
    )
    glyph.draw(transform)
    d = pen.getCommands()
    if not d:
        raise RuntimeError(f"字形路径为空：{char}")
    return d


def write_glyphs(paths: dict[str, str]) -> None:
    lines = [
        '"""由 scripts/build_assets.py 生成，请勿手动修改。',
        "",
        "汉字轮廓来自 Noto Serif TC（SIL Open Font License 1.1）。",
        '"""',
        "",
        "GLYPHS = {",
    ]
    for char, d in paths.items():
        lines.append(f"    {char!r}: (")
        # 路径很长，按 100 字符折行，便于阅读
        chunks = [d[i:i + 100] for i in range(0, len(d), 100)]
        for chunk in chunks:
            lines.append(f"        {chunk!r}")
        lines.append("    ),")
    lines.append("}")
    lines.append("")
    (ROOT / "engine" / "glyphs.py").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def write_piece_svg(path: Path, char: str, color: str, label: str, d: str) -> None:
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="-50 -50 100 100" width="100" height="100" role="img" aria-label="{label}">
  <title>{label}</title>
  <defs>
    <filter id="shadow" x="-40%" y="-40%" width="180%" height="180%">
      <feDropShadow dx="0" dy="2.2" stdDeviation="2.2" flood-color="#4a3214" flood-opacity=".22"/>
    </filter>
  </defs>
  <circle r="44" fill="#faf4e6" stroke="{color}" stroke-width="2.4" filter="url(#shadow)"/>
  <circle r="37" fill="none" stroke="{color}" stroke-width="1.4" opacity=".3"/>
  <path d="{d}" fill="{color}"/>
</svg>
"""
    path.write_text(svg, encoding="utf-8", newline="\n")


def main() -> None:
    font_file = fetch_font()
    font = TTFont(font_file)
    glyph_set = font.getGlyphSet()

    paths = {char: glyph_path(font, glyph_set, char) for char in GLYPH_TEXT}
    write_glyphs(paths)
    print("已生成 engine/glyphs.py")

    pieces_dir = ROOT / "assets" / "pieces"
    pieces_dir.mkdir(parents=True, exist_ok=True)
    for key, char, color, label in PIECES:
        write_piece_svg(pieces_dir / f"{key}.svg", char, color, label, paths[char])
    print(f"已生成 {len(PIECES)} 个棋子 SVG")


if __name__ == "__main__":
    main()
