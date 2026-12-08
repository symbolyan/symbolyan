"""中国象棋规则引擎（纯标准库，无第三方依赖）。

坐标约定：
    行 r = 0..9，从上到下；列 c = 0..8，从左到右。
    黑方在上方（r=0 为黑方底线），红方在下方（r=9 为红方底线）。

棋子编码：
    红：K 帅  A 仕  E 相  H 马  R 车  C 炮  P 兵
    黑：k 将  a 士  e 象  h 马  r 车  c 炮  p 卒
    空：.
"""

from __future__ import annotations

from dataclasses import dataclass, field

RED = "red"
BLACK = "black"
EMPTY = "."

BOARD_ROWS = 10
BOARD_COLS = 9

ORTHO = ((-1, 0), (1, 0), (0, -1), (0, 1))
DIAG = ((-1, -1), (-1, 1), (1, -1), (1, 1))
DIAG2 = ((-2, -2), (-2, 2), (2, -2), (2, 2))
HORSE = (
    (-2, -1), (-2, 1), (-1, -2), (-1, 2),
    (1, -2), (1, 2), (2, -1), (2, 1),
)

INITIAL_BOARD = [
    "rheakaehr",
    ".........",
    ".c.....c.",
    "p.p.p.p.p",
    ".........",
    ".........",
    "P.P.P.P.P",
    ".C.....C.",
    ".........",
    "RHEAKAEHR",
]

PIECE_CHARS = set("KAEHRCPkaehrcp")


def other(color: str) -> str:
    return BLACK if color == RED else RED


def color_of(piece: str) -> str | None:
    if piece == EMPTY:
        return None
    return RED if piece.isupper() else BLACK


def kind_of(piece: str) -> str:
    return piece.upper()


def inside(r: int, c: int) -> bool:
    return 0 <= r < BOARD_ROWS and 0 <= c < BOARD_COLS


def in_palace(color: str, r: int, c: int) -> bool:
    if not (3 <= c <= 5):
        return False
    return 7 <= r <= 9 if color == RED else 0 <= r <= 2


def on_own_side(color: str, r: int) -> bool:
    return r >= 5 if color == RED else r <= 4


def crossed_river(color: str, r: int) -> bool:
    return r <= 4 if color == RED else r >= 5


@dataclass(frozen=True)
class Move:
    fr: int
    fc: int
    tr: int
    tc: int
    piece: str
    captured: str = EMPTY

    @property
    def color(self) -> str:
        return color_of(self.piece)  # type: ignore[return-value]

    @property
    def kind(self) -> str:
        return kind_of(self.piece)


@dataclass
class Status:
    over: bool
    winner: str | None
    reason: str | None
    in_check: bool
    legal: list[Move] = field(default_factory=list)


def _add(
    moves: list[Move],
    grid: list[list[str]],
    fr: int,
    fc: int,
    tr: int,
    tc: int,
    color: str,
) -> None:
    if not inside(tr, tc):
        return
    target = grid[tr][tc]
    if target != EMPTY and color_of(target) == color:
        return
    moves.append(Move(fr, fc, tr, tc, grid[fr][fc], target))


def pseudo_moves(grid: list[list[str]], color: str) -> list[Move]:
    """生成伪合法着法（不检查走后己方是否被将军）。"""
    moves: list[Move] = []
    forward = -1 if color == RED else 1
    enemy_king = "k" if color == RED else "K"

    for r in range(BOARD_ROWS):
        for c in range(BOARD_COLS):
            piece = grid[r][c]
            if piece == EMPTY or color_of(piece) != color:
                continue
            k = kind_of(piece)

            if k == "K":
                for dr, dc in ORTHO:
                    tr, tc = r + dr, c + dc
                    if in_palace(color, tr, tc):
                        _add(moves, grid, r, c, tr, tc, color)
                # 白脸将：同一列且中间无子时，可以“吃掉”对方将/帅
                for dr in (-1, 1):
                    tr = r + dr
                    while inside(tr, c):
                        q = grid[tr][c]
                        if q != EMPTY:
                            if q == enemy_king:
                                moves.append(Move(r, c, tr, c, piece, q))
                            break
                        tr += dr

            elif k == "A":
                for dr, dc in DIAG:
                    tr, tc = r + dr, c + dc
                    if in_palace(color, tr, tc):
                        _add(moves, grid, r, c, tr, tc, color)

            elif k == "E":
                for dr, dc in DIAG2:
                    tr, tc = r + dr, c + dc
                    if not inside(tr, tc) or not on_own_side(color, tr):
                        continue
                    er, ec = r + dr // 2, c + dc // 2
                    if grid[er][ec] != EMPTY:
                        continue
                    _add(moves, grid, r, c, tr, tc, color)

            elif k == "H":
                for dr, dc in HORSE:
                    tr, tc = r + dr, c + dc
                    if not inside(tr, tc):
                        continue
                    if abs(dr) == 2:
                        lr, lc = r + dr // 2, c
                    else:
                        lr, lc = r, c + dc // 2
                    if grid[lr][lc] != EMPTY:
                        continue
                    _add(moves, grid, r, c, tr, tc, color)

            elif k == "R":
                for dr, dc in ORTHO:
                    tr, tc = r + dr, c + dc
                    while inside(tr, tc):
                        q = grid[tr][tc]
                        if q == EMPTY:
                            _add(moves, grid, r, c, tr, tc, color)
                        else:
                            if color_of(q) != color:
                                _add(moves, grid, r, c, tr, tc, color)
                            break
                        tr += dr
                        tc += dc

            elif k == "C":
                for dr, dc in ORTHO:
                    tr, tc = r + dr, c + dc
                    screen = False
                    while inside(tr, tc):
                        q = grid[tr][tc]
                        if not screen:
                            if q == EMPTY:
                                _add(moves, grid, r, c, tr, tc, color)
                            else:
                                screen = True
                        elif q != EMPTY:
                            if color_of(q) != color:
                                _add(moves, grid, r, c, tr, tc, color)
                            break
                        tr += dr
                        tc += dc

            elif k == "P":
                _add(moves, grid, r, c, r + forward, c, color)
                if crossed_river(color, r):
                    _add(moves, grid, r, c, r, c - 1, color)
                    _add(moves, grid, r, c, r, c + 1, color)

    return moves


def apply_to_grid(grid: list[list[str]], move: Move) -> list[list[str]]:
    new_grid = [row[:] for row in grid]
    new_grid[move.tr][move.tc] = new_grid[move.fr][move.fc]
    new_grid[move.fr][move.fc] = EMPTY
    return new_grid


def find_king(grid: list[list[str]], color: str) -> tuple[int, int] | None:
    target = "K" if color == RED else "k"
    for r in range(BOARD_ROWS):
        for c in range(BOARD_COLS):
            if grid[r][c] == target:
                return (r, c)
    return None


def is_attacked(grid: list[list[str]], r: int, c: int, by_color: str) -> bool:
    for move in pseudo_moves(grid, by_color):
        if move.tr == r and move.tc == c:
            return True
    return False


def is_in_check(grid: list[list[str]], color: str) -> bool:
    king = find_king(grid, color)
    if king is None:
        return True
    return is_attacked(grid, king[0], king[1], other(color))


def legal_moves(grid: list[list[str]], color: str) -> list[Move]:
    result: list[Move] = []
    for move in pseudo_moves(grid, color):
        # “白脸将”只是检测将军用的伪着法，不能真的把对方老将吃掉。
        if move.captured != EMPTY and kind_of(move.captured) == "K":
            continue
        new_grid = apply_to_grid(grid, move)
        if not is_in_check(new_grid, color):
            result.append(move)
    return result


def position_key(grid: list[list[str]], turn: str) -> str:
    return "/".join("".join(row) for row in grid) + " " + ("r" if turn == RED else "b")


class Board:
    def __init__(self, grid: list[list[str]] | None = None, turn: str = RED):
        if grid is None:
            grid = [list(row) for row in INITIAL_BOARD]
        self.grid = [row[:] for row in grid]
        self.turn = turn

    @classmethod
    def from_lines(cls, lines: list[str], turn: str = RED) -> "Board":
        if len(lines) != BOARD_ROWS:
            raise ValueError("棋盘必须有 10 行")
        grid: list[list[str]] = []
        for line in lines:
            if len(line) != BOARD_COLS:
                raise ValueError("棋盘每行必须有 9 列")
            row = list(line)
            for ch in row:
                if ch != EMPTY and ch not in PIECE_CHARS:
                    raise ValueError(f"未知棋子：{ch}")
            grid.append(row)
        if find_king(grid, RED) is None or find_king(grid, BLACK) is None:
            raise ValueError("棋盘必须同时包含红帅和黑将")
        return cls(grid, turn)

    def lines(self) -> list[str]:
        return ["".join(row) for row in self.grid]

    def copy(self) -> "Board":
        return Board(self.grid, self.turn)

    def apply(self, move: Move) -> None:
        self.grid = apply_to_grid(self.grid, move)
        self.turn = other(self.turn)

    def pseudo_moves(self) -> list[Move]:
        return pseudo_moves(self.grid, self.turn)

    def legal_moves(self) -> list[Move]:
        return legal_moves(self.grid, self.turn)

    def is_in_check(self, color: str | None = None) -> bool:
        return is_in_check(self.grid, color or self.turn)

    def status(self) -> Status:
        moves = self.legal_moves()
        checked = self.is_in_check(self.turn)
        if not moves:
            # 象棋里“困毙”同样判负，所以无子可走一律算输。
            return Status(
                over=True,
                winner=other(self.turn),
                reason="checkmate" if checked else "stalemate",
                in_check=checked,
                legal=moves,
            )
        return Status(
            over=False,
            winner=None,
            reason=None,
            in_check=checked,
            legal=moves,
        )

    def position_key(self) -> str:
        return position_key(self.grid, self.turn)

    def to_fen(self) -> str:
        rows = []
        for row in self.grid:
            out = []
            empty = 0
            for ch in row:
                if ch == EMPTY:
                    empty += 1
                else:
                    if empty:
                        out.append(str(empty))
                        empty = 0
                    out.append(ch)
            if empty:
                out.append(str(empty))
            rows.append("".join(out))
        return "/".join(rows) + (" w" if self.turn == RED else " b")

    @classmethod
    def from_fen(cls, fen: str) -> "Board":
        parts = fen.strip().split()
        if not parts:
            raise ValueError("空 FEN")
        rows = parts[0].split("/")
        if len(rows) != BOARD_ROWS:
            raise ValueError("FEN 必须有 10 行")
        grid: list[list[str]] = []
        for row in rows:
            out: list[str] = []
            for ch in row:
                if ch.isdigit():
                    out.extend([EMPTY] * int(ch))
                else:
                    out.append(ch)
            if len(out) != BOARD_COLS:
                raise ValueError("FEN 每行必须有 9 列")
            grid.append(out)
        turn = BLACK if len(parts) > 1 and parts[1] == "b" else RED
        return cls(grid, turn)


def repetition_draw(history: list[str]) -> bool:
    """严格版重复局面判和。

    只有当前局面与 4 个半回合前、8 个半回合前完全相同才判和，
    也就是双方连续两个来回重复了同一段着法。中间夹了别的局面不算。

    相同局面的最短重现间隔是 4 个半回合（局面包含走子方），
    因此这里检查 -1、-5、-9 三个位置。
    """
    return len(history) >= 9 and history[-1] == history[-5] == history[-9]
