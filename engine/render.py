"""生成棋盘 SVG 和 README。"""

from __future__ import annotations

import hashlib
from pathlib import Path
from urllib.parse import quote

from .board import BLACK, EMPTY, RED, Board, Move, color_of
from .game import board_from_state, result_text, side_text
from .glyphs import GLYPHS
from .notation import PIECE_NAMES, group_moves, notation_map

PIECE_GLYPH = {
    "K": "帥",
    "A": "仕",
    "E": "相",
    "H": "傌",
    "R": "俥",
    "C": "炮",
    "P": "兵",
    "k": "將",
    "a": "士",
    "e": "象",
    "h": "馬",
    "r": "車",
    "c": "砲",
    "p": "卒",
}

PIECE_HEX = {
    RED: "#a3261e",
    BLACK: "#241f1a",
}

BOARD_W = 760
BOARD_H = 840
MARGIN_X = 68
MARGIN_Y = 69
SPACING = 78

RIVER_CHARS = ("楚", "河", "漢", "界")
RIVER_POS = ((268, 421), (332, 421), (428, 421), (492, 421))
RIVER_SCALE = 0.44


def _x(col: int) -> float:
    return MARGIN_X + col * SPACING


def _y(row: int) -> float:
    return MARGIN_Y + row * SPACING


def _line(x1, y1, x2, y2, width=1.6) -> str:
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="#7a4a22" stroke-width="{width}" stroke-linecap="round"/>'
    )


def _star(col: int, row: int) -> str:
    x, y = _x(col), _y(row)
    d, g = 10, 5
    return "".join(
        _line(*seg, 1.3)
        for seg in (
            (x - d, y, x - g, y),
            (x + g, y, x + d, y),
            (x, y - d, x, y - g),
            (x, y + g, x, y + d),
        )
    )


def _grid_svg() -> str:
    parts: list[str] = []
    for r in range(10):
        parts.append(_line(_x(0), _y(r), _x(8), _y(r), 2.8 if r in (0, 9) else 1.6))
    for c in range(9):
        if c in (0, 8):
            parts.append(_line(_x(c), _y(0), _x(c), _y(9), 2.8))
        else:
            parts.append(_line(_x(c), _y(0), _x(c), _y(4), 1.6))
            parts.append(_line(_x(c), _y(5), _x(c), _y(9), 1.6))

    # 九宫
    parts.append(_line(_x(3), _y(0), _x(5), _y(2)))
    parts.append(_line(_x(5), _y(0), _x(3), _y(2)))
    parts.append(_line(_x(3), _y(7), _x(5), _y(9)))
    parts.append(_line(_x(5), _y(7), _x(3), _y(9)))

    # 炮位和兵位的小十字
    for col, row in (
        (1, 2), (7, 2), (1, 7), (7, 7),
        (0, 3), (2, 3), (4, 3), (6, 3), (8, 3),
        (0, 6), (2, 6), (4, 6), (6, 6), (8, 6),
    ):
        parts.append(_star(col, row))

    return "".join(parts)


def _piece_group(code: str, x: float, y: float) -> str:
    color = PIECE_HEX[color_of(code)]  # type: ignore[index]
    glyph = PIECE_GLYPH[code]
    return (
        f'<g transform="translate({x},{y})">'
        f'<circle r="34" fill="#faf4e6" stroke="{color}" stroke-width="2.2" filter="url(#piece-shadow)"/>'
        f'<circle r="28.5" fill="none" stroke="{color}" stroke-width="1.2" opacity=".3"/>'
        f'<use href="#g-{glyph}" fill="{color}" transform="scale(0.54)"/>'
        "</g>"
    )


def board_svg(state: dict) -> str:
    board = board_from_state(state)
    last = state["moves"][-1] if state.get("moves") else None

    defs_chars = set(PIECE_GLYPH.values()) | set(RIVER_CHARS)
    defs = "".join(
        f'<g id="g-{ch}"><path d="{GLYPHS[ch]}"/></g>' for ch in sorted(defs_chars)
    )

    highlight_under = ""
    highlight_over = ""
    if last:
        fr, fc = last["from"]
        tr, tc = last["to"]
        highlight_under = (
            f'<circle cx="{_x(fc)}" cy="{_y(fr)}" r="30" fill="#c9a227" opacity=".14"/>'
            f'<circle cx="{_x(tc)}" cy="{_y(tr)}" r="31" fill="#c9a227" opacity=".10"/>'
        )
        highlight_over = (
            f'<circle cx="{_x(tc)}" cy="{_y(tr)}" r="39" fill="none" stroke="#b8860b" '
            f'stroke-width="3" opacity=".85"/>'
        )

    pieces = []
    for r in range(10):
        for c in range(9):
            code = board.grid[r][c]
            if code != EMPTY:
                pieces.append(_piece_group(code, _x(c), _y(r)))

    river = "".join(
        f'<use href="#g-{ch}" fill="#7a4a22" opacity=".72" '
        f'transform="translate({rx},{ry}) scale({RIVER_SCALE})"/>'
        for ch, (rx, ry) in zip(RIVER_CHARS, RIVER_POS)
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BOARD_W} {BOARD_H}" '
        f'width="{BOARD_W}" height="{BOARD_H}" role="img" aria-label="中国象棋棋盘，红方在下，黑方在上">'
        "<title>中国象棋棋盘</title>"
        "<defs>"
        '<linearGradient id="board-wood" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#f0d6a6"/>'
        '<stop offset="100%" stop-color="#e2bf83"/>'
        "</linearGradient>"
        '<filter id="piece-shadow" x="-40%" y="-40%" width="180%" height="180%">'
        '<feDropShadow dx="0" dy="2.2" stdDeviation="2.2" flood-color="#4a3214" flood-opacity=".24"/>'
        "</filter>"
        f"{defs}"
        "</defs>"
        f'<rect x="0" y="0" width="{BOARD_W}" height="{BOARD_H}" rx="14" fill="url(#board-wood)"/>'
        '<rect x="24" y="24" width="712" height="792" rx="10" fill="none" '
        'stroke="#8b5e34" stroke-width="5" opacity=".38"/>'
        f"{_grid_svg()}"
        f"{river}"
        f"{highlight_under}"
        f'{"".join(pieces)}'
        f"{highlight_over}"
        "</svg>\n"
    )


def board_version(svg: str) -> str:
    return hashlib.sha1(svg.encode("utf-8")).hexdigest()[:10]


def user_link(user: str) -> str:
    safe = quote(user, safe="")
    return f"[@{user}](https://github.com/{safe})"


def issue_url(repo: str, title: str) -> str:
    body = "直接点“提交新 Issue”即可，不需要修改任何内容。"
    return (
        f"https://github.com/{repo}/issues/new"
        f"?title={quote(title, safe='')}&body={quote(body, safe='')}"
    )


def move_url(repo: str, notation: str, ply: int) -> str:
    return issue_url(repo, f"象棋|走棋|{notation}|{ply}")


def render_readme(state: dict, repo: str, owner: str, version: str) -> str:
    board = board_from_state(state)
    result = state.get("result")
    moves = state.get("moves", [])
    lines: list[str] = []

    lines.append(f"# {owner} 的社区象棋")
    lines.append("")
    lines.append(
        "> **下一手，由你决定。**"
    )
    lines.append(">")
    lines.append(
        "> 这是一盘由所有人一起下的中国象棋。点下面的走法，提交一个 Issue，"
        "GitHub Actions 会自动校验、落子，并把最新局面写回这块棋盘。"
    )
    lines.append(">")
    lines.append(
        "> 玩法参考 [timburgan/timburgan](https://github.com/timburgan/timburgan)："
        "把棋盘交给每一个路过的人。这里换成了中国象棋规则和中文记谱。"
    )
    lines.append("")

    if result:
        lines.append(f"**对局结束：{result_text(result)}**")
    else:
        status = (
            f"**对局进行中** · 轮到 **{side_text(board.turn)}** 走棋 · "
            f"已走 **{len(moves)}** 手"
        )
        if board.is_in_check(board.turn):
            status += " · **将军！**"
        lines.append(status)
    lines.append("")
    lines.append(f"![中国象棋棋盘](assets/board.svg?v={version})")
    lines.append("")

    if moves:
        last = moves[-1]
        lines.append(
            f"上一步：**{last['notation']}**（{user_link(last['user'])}）"
            " · 同一人不能连续走两步。"
        )
        lines.append("")

    if result:
        lines.append("## 开新局")
        lines.append("")
        lines.append("这盘已经结束。")
        lines.append("")
        lines.append(f"[**开新局**]({issue_url(repo, '象棋|新局')})")
        lines.append("")
    else:
        legal = board.legal_moves()
        groups = group_moves(board.grid, legal)
        lines.append(f"## 轮到{side_text(board.turn)}走")
        lines.append("")
        lines.append("| 棋子 | 可走 |")
        lines.append("|:---:|---|")
        for label, items in groups:
            links = []
            for notation, _move in items:
                links.append(f"[{notation}]({move_url(repo, notation, len(moves))})")
            lines.append(f"| **{label}** | {' · '.join(links)} |")
        lines.append("")

    lines.append("## 最近 5 步")
    lines.append("")
    if moves:
        lines.append("| 手数 | 方 | 走法 | 棋手 |")
        lines.append("|---:|:---:|---|---|")
        for move in reversed(moves[-5:]):
            side = "红" if move["color"] == RED else "黑"
            lines.append(
                f"| {move['ply']} | {side} | **{move['notation']}** | "
                f"{user_link(move['user'])} |"
            )
    else:
        lines.append("还没有人走棋，等你来走第一步。")
    lines.append("")

    lines.append("## 排行榜")
    lines.append("")
    leaderboard = [
        (user, count)
        for user, count in state.get("leaderboard", {}).items()
        if user.lower() != owner.lower()
    ]
    leaderboard.sort(key=lambda item: (-item[1], item[0].lower()))
    if leaderboard:
        lines.append("| 走棋数 | 棋手 |")
        lines.append("|---:|---|")
        for user, count in leaderboard[:20]:
            lines.append(f"| {count} | {user_link(user)} |")
        lines.append("")
        lines.append("房主不计入排行榜。")
    else:
        lines.append("还没有人上榜。房主不计入排行榜。")
    lines.append("")

    lines.append("## 怎么玩")
    lines.append("")
    lines.append("1. 点上面任意一个走法链接，GitHub 会打开一个预填好的 Issue。")
    lines.append("2. 直接点页面底部的 **提交** 按钮，不需要改任何内容。")
    lines.append("3. GitHub Actions 会自动校验走法、落子、更新这页 README，并关闭 Issue。")
    lines.append("4. 同一个人不能连续走两步；对局结束后可以开新局。")
    lines.append("")
    if not result:
        lines.append(
            f"房主可以随时[开新局]({issue_url(repo, '象棋|新局')})"
            "（对局进行中只有房主可以，对局结束后任何人都可以）。"
        )
        lines.append("")
    lines.append(
        "判和规则：**当前局面与 4 个半回合前、8 个半回合前完全相同**才判和，"
        "也就是双方连续两个来回重复同一段着法。详见 [完整规则](docs/RULES.md)。"
    )
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 关于这盘棋")
    lines.append("")
    lines.append(
        "- 规则与判和细节见 [完整规则](docs/RULES.md)。"
    )
    lines.append(
        "- 界面只显示中文记谱（如 `炮二平五`），不出现英文坐标缩写。"
    )
    lines.append(
        "- 棋子字形来自 [Noto Serif TC](https://fonts.google.com/noto/specimen/Noto+Serif+TC)，"
        "按 SIL Open Font License 1.1 使用，许可证见 [docs/OFL.txt](docs/OFL.txt)。"
    )
    lines.append(
        "- 运行时不依赖第三方库，只使用 Python 标准库。"
    )
    lines.append("")

    return "\n".join(lines)


def write_outputs(
    state: dict,
    repo: str,
    owner: str,
    root: str | Path,
) -> tuple[str, str]:
    root = Path(root)
    svg = board_svg(state)
    version = board_version(svg)
    (root / "assets").mkdir(parents=True, exist_ok=True)
    (root / "assets" / "board.svg").write_text(svg, encoding="utf-8", newline="\n")
    readme = render_readme(state, repo, owner, version)
    (root / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    return svg, readme
