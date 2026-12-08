"""初始化或重新生成 README / 棋盘。"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.game import load_state, new_state, save_state  # noqa: E402
from engine.render import write_outputs  # noqa: E402

DEFAULT_REPO = os.environ.get("XIANGQI_REPO", "WZHER/WZHER")
STATE_PATH = ROOT / "state" / "current.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 README 和棋盘")
    parser.add_argument(
        "--repo",
        default=DEFAULT_REPO,
        help="GitHub 仓库，格式 owner/repo",
    )
    parser.add_argument(
        "--owner",
        default=os.environ.get("XIANGQI_OWNER", ""),
        help="仓库主人，默认取 repo 的第一段",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="重置为初始局面（用于部署新仓库）",
    )
    args = parser.parse_args()

    repo = args.repo.strip()
    owner = (args.owner or repo.split("/")[0]).strip()

    (ROOT / "games").mkdir(parents=True, exist_ok=True)
    keep = ROOT / "games" / ".gitkeep"
    if not keep.exists():
        keep.write_text("", encoding="utf-8")

    if args.fresh:
        state = new_state()
        save_state(STATE_PATH, state)
    elif STATE_PATH.exists():
        state = load_state(STATE_PATH)
    else:
        state = new_state()
        save_state(STATE_PATH, state)

    write_outputs(state, repo, owner, ROOT)
    print(f"已为 {repo} 生成 README.md 和 assets/board.svg")
    print("当前手数：", len(state.get("moves", [])))


if __name__ == "__main__":
    main()
