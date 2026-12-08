"""随机对局压力测试：检查每步记谱唯一、状态一致、无崩溃。

用法：python -m scripts.stress [局数]
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.board import Board, kind_of  # noqa: E402
from engine.notation import notation_map  # noqa: E402


def play_one(rng: random.Random, max_plies: int = 400) -> tuple[int, str]:
    board = Board()
    history = [board.position_key()]
    for ply in range(1, max_plies + 1):
        moves = board.legal_moves()
        if not moves:
            return ply - 1, "checkmate" if board.is_in_check(board.turn) else "stalemate"
        names = notation_map(board.grid, moves)  # 冲突会抛异常
        assert len(names) == len(moves), (len(names), len(moves))
        move = rng.choice(moves)
        board.apply(move)
        history.append(board.position_key())
        if len(history) >= 9 and history[-1] == history[-5] == history[-9]:
            return ply, "repetition"
    return max_plies, "limit"


def main() -> None:
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 300
    rng = random.Random(20261208)
    stats: dict[str, int] = {}
    longest = 0
    for _ in range(rounds):
        plies, reason = play_one(rng)
        stats[reason] = stats.get(reason, 0) + 1
        longest = max(longest, plies)
    print("局数：", rounds)
    print("最长手数：", longest)
    print("结束原因：", stats)


if __name__ == "__main__":
    main()
