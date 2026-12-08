"""中文记谱：生成“炮二平五”这样的着法名称。

走法名称只在 README 和 Issue 标题里出现，不暴露 e2e4 这类坐标。
解析时不做语法分析，而是把当前所有合法着法先生成名称，
再用名称反查走法，因此不会出现记谱歧义或拼写错误。
"""

from __future__ import annotations

from .board import (
    BLACK,
    EMPTY,
    RED,
    Move,
    color_of,
    kind_of,
)

NUM_CN = "一二三四五六七八九"

PIECE_NAMES = {
    "K": "帅",
    "A": "仕",
    "E": "相",
    "H": "马",
    "R": "车",
    "C": "炮",
    "P": "兵",
    "k": "将",
    "a": "士",
    "e": "象",
    "h": "马",
    "r": "车",
    "c": "炮",
    "p": "卒",
}

PIECE_ORDER = {
    "车": 0, "車": 0,
    "马": 1, "馬": 1,
    "炮": 2, "砲": 2,
    "兵": 3, "卒": 3,
    "帅": 4, "將": 4,
    "仕": 5, "士": 5,
    "相": 6, "象": 6,
}


def file_number(color: str, col: int) -> int:
    """红方从右往左数 1-9，黑方从左往右数 1-9。"""
    return 9 - col if color == RED else col + 1


def numeral(color: str, n: int) -> str:
    if color == RED:
        return NUM_CN[n - 1]
    return str(n)


def _prefix(count: int, index: int) -> str:
    if count == 2:
        return ("前", "后")[index]
    if count == 3:
        return ("前", "中", "后")[index]
    # 四个及以上：前、二、三、……、后（兵在同一列最多可能出现五个）
    if index == 0:
        return "前"
    if index == count - 1:
        return "后"
    return NUM_CN[index]


def piece_name(piece: str) -> str:
    return PIECE_NAMES[piece]


def _head(grid: list[list[str]], move: Move) -> str:
    color = color_of(move.piece)
    assert color is not None
    name = PIECE_NAMES[move.piece]

    # 同一列上是否有同种同色的棋子，需要“前/后”区分
    same_file = [
        r for r in range(10)
        if grid[r][move.fc] == move.piece
    ]
    if len(same_file) > 1:
        # 红方行号越小越靠前（更接近黑方），黑方相反
        ordered = sorted(same_file, reverse=(color == BLACK))
        index = ordered.index(move.fr)
        return _prefix(len(ordered), index) + name
    return name + numeral(color, file_number(color, move.fc))


def move_notation(grid: list[list[str]], move: Move) -> str:
    color = color_of(move.piece)
    assert color is not None
    head = _head(grid, move)

    if move.tr == move.fr:
        action = "平"
        target = numeral(color, file_number(color, move.tc))
    else:
        forward = move.tr < move.fr if color == RED else move.tr > move.fr
        action = "进" if forward else "退"
        if kind_of(move.piece) in ("K", "R", "C", "P"):
            target = numeral(color, abs(move.tr - move.fr))
        else:
            # 马、相/象、仕/士：进退后面写目标列
            target = numeral(color, file_number(color, move.tc))

    return head + action + target


def long_notation(grid: list[list[str]], move: Move) -> str:
    """五字记谱，用于极少数“两条纵线各有两个以上兵”等重名局面。

    例如红方第 7 条纵线上的前兵进一步，写作“前兵七进一”。
    """
    color = color_of(move.piece)
    assert color is not None
    name = PIECE_NAMES[move.piece]
    same_file = [
        r for r in range(10)
        if grid[r][move.fc] == move.piece
    ]
    if len(same_file) > 1:
        ordered = sorted(same_file, reverse=(color == BLACK))
        index = ordered.index(move.fr)
        head = _prefix(len(ordered), index) + name + numeral(
            color, file_number(color, move.fc)
        )
    else:
        head = name + numeral(color, file_number(color, move.fc))

    if move.tr == move.fr:
        return head + "平" + numeral(color, file_number(color, move.tc))
    forward = move.tr < move.fr if color == RED else move.tr > move.fr
    action = "进" if forward else "退"
    if kind_of(move.piece) in ("K", "R", "C", "P"):
        target = numeral(color, abs(move.tr - move.fr))
    else:
        target = numeral(color, file_number(color, move.tc))
    return head + action + target


def notation_map(grid: list[list[str]], moves: list[Move]) -> dict[str, Move]:
    """生成 名称 -> 走法 的映射。

    正常局面用四字记谱；如果同一方有两条纵线各有两个以上的兵/卒，
    “前兵进一”会重名，这时自动改用五字记谱（前兵七进一）。
    """
    grouped: dict[str, list[Move]] = {}
    for move in moves:
        grouped.setdefault(move_notation(grid, move), []).append(move)

    result: dict[str, Move] = {}
    for name, items in grouped.items():
        if len(items) == 1:
            result[name] = items[0]
            continue
        for move in items:
            long_name = long_notation(grid, move)
            if long_name in result or long_name in grouped:
                raise ValueError(f"记谱冲突：{long_name}")
            result[long_name] = move
    return result


def group_moves(
    grid: list[list[str]], moves: list[Move]
) -> list[tuple[str, list[tuple[str, Move]]]]:
    """按棋子分组，返回 [(棋子名, [(记谱, 走法), ...]), ...]。"""
    names = notation_map(grid, moves)
    by_coord = {
        (move.fr, move.fc, move.tr, move.tc): name
        for name, move in names.items()
    }
    groups: dict[str, list[tuple[str, Move]]] = {}
    for move in moves:
        name = by_coord[(move.fr, move.fc, move.tr, move.tc)]
        label = PIECE_NAMES[move.piece]
        groups.setdefault(label, []).append((name, move))

    def sort_key(item: tuple[str, list[tuple[str, Move]]]) -> tuple[int, str]:
        label = item[0]
        return (PIECE_ORDER.get(label, 99), label)

    for label in groups:
        groups[label].sort(
            key=lambda pair: (
                pair[1].fc,
                pair[1].fr,
                pair[1].tr,
                pair[1].tc,
            )
        )
    return sorted(groups.items(), key=sort_key)
