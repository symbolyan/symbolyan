"""对局状态管理：读/写 state/current.json，落子，判和，归档。"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .board import (
    BLACK,
    RED,
    Board,
    Move,
    Status,
    repetition_draw,
)
from .notation import notation_map

STATE_VERSION = 1


class MoveError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class PlayResult:
    move: Move
    notation: str
    status: Status
    result: dict | None
    in_check: bool


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_state(game_no: int = 1, timestamp: str | None = None) -> dict:
    board = Board()
    return {
        "version": STATE_VERSION,
        "game_no": game_no,
        "started_at": timestamp or now_iso(),
        "ended_at": None,
        "board": board.lines(),
        "turn": board.turn,
        "moves": [],
        "history": [board.position_key()],
        "result": None,
        "last_mover": None,
        "last_move_at": None,
        "last_issue": None,
        "leaderboard": {},
        "handled_issues": [],
        "archived": False,
    }


def load_state(path: str | os.PathLike[str]) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        state = json.load(f)
    if state.get("version") != STATE_VERSION:
        raise ValueError(f"不支持的 state 版本：{state.get('version')}")
    return state


def save_state(path: str | os.PathLike[str], state: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, p)


def board_from_state(state: dict) -> Board:
    return Board.from_lines(state["board"], state["turn"])


def legal_moves_for_state(state: dict) -> tuple[Board, list[Move], dict[str, Move]]:
    board = board_from_state(state)
    moves = board.legal_moves()
    names = notation_map(board.grid, moves)
    return board, moves, names


def count_move(state: dict, user: str, owner: str) -> None:
    """排行榜：房主不计入，和原项目一致。"""
    if user.lower() == owner.lower():
        return
    board = state.setdefault("leaderboard", {})
    board[user] = board.get(user, 0) + 1


def play_move(
    state: dict,
    notation: str,
    user: str,
    issue_number: int,
    owner: str,
    timestamp: str | None = None,
) -> PlayResult:
    board = board_from_state(state)
    legal = board.legal_moves()
    names = notation_map(board.grid, legal)
    if notation not in names:
        raise MoveError("illegal", f"“{notation}”不是当前局面下的合法走法。")
    move = names[notation]
    color = board.turn
    captured = move.captured

    board.apply(move)
    ts = timestamp or now_iso()

    move_record = {
        "ply": len(state["moves"]) + 1,
        "color": color,
        "notation": notation,
        "user": user,
        "issue": issue_number,
        "at": ts,
        "from": [move.fr, move.fc],
        "to": [move.tr, move.tc],
        "captured": None if captured == "." else captured,
    }

    state["moves"].append(move_record)
    state["board"] = board.lines()
    state["turn"] = board.turn
    state["history"].append(board.position_key())
    state["last_mover"] = user
    state["last_move_at"] = ts
    state["last_issue"] = issue_number

    status = board.status()
    result = None
    if status.over:
        result = {
            "type": "win",
            "winner": status.winner,
            "reason": status.reason,
        }
    elif repetition_draw(state["history"]):
        result = {"type": "draw", "winner": None, "reason": "repetition"}

    if result:
        state["result"] = result
        state["ended_at"] = ts
    else:
        state["result"] = None
        state["ended_at"] = None

    count_move(state, user, owner)
    state["handled_issues"] = (state.get("handled_issues", []) + [issue_number])[-200:]

    return PlayResult(
        move=move,
        notation=notation,
        status=status,
        result=result,
        in_check=board.is_in_check(board.turn),
    )


def start_new_game(state: dict, timestamp: str | None = None) -> dict:
    fresh = new_state(state.get("game_no", 1) + 1, timestamp)
    fresh["leaderboard"] = dict(state.get("leaderboard", {}))
    fresh["handled_issues"] = list(state.get("handled_issues", []))[-200:]
    return fresh


def archive_game(state: dict, games_dir: str | os.PathLike[str]) -> Path:
    d = Path(games_dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"game-{state['game_no']:04d}.json"
    payload = {
        "game_no": state["game_no"],
        "started_at": state.get("started_at"),
        "ended_at": state.get("ended_at"),
        "result": state.get("result"),
        "moves": state.get("moves", []),
        "board": state.get("board"),
        "turn": state.get("turn"),
        "history": state.get("history"),
    }
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")
    state["archived"] = True
    return path


RESULT_REASONS = {
    "checkmate": "将杀",
    "stalemate": "困毙",
    "repetition": "连续重复同一局面",
}


def result_text(result: dict | None) -> str:
    if not result:
        return ""
    if result["type"] == "draw":
        return f"和棋（{RESULT_REASONS.get(result.get('reason'), result.get('reason'))}）"
    side = "红方" if result.get("winner") == RED else "黑方"
    reason = RESULT_REASONS.get(result.get("reason"), result.get("reason"))
    return f"{side}胜（{reason}）"


def side_text(color: str) -> str:
    return "红方" if color == RED else "黑方"
