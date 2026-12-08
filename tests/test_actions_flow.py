from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import scripts.handle_issue as bot
from engine.game import load_state, new_state, save_state


class ActionsFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "state").mkdir()
        self.state_path = self.root / "state" / "current.json"
        save_state(self.state_path, new_state())
        self.games_dir = self.root / "games"

        self.saved = (bot.ROOT, bot.STATE_PATH, bot.GAMES_DIR)
        bot.ROOT = self.root
        bot.STATE_PATH = self.state_path
        bot.GAMES_DIR = self.games_dir

        self.comments: list[tuple[int, str]] = []
        self.pushes: list[str] = []
        bot.react = lambda *args, **kwargs: None
        bot.close = lambda *args, **kwargs: None
        bot.comment = lambda repo, issue, body: self.comments.append((issue, body))
        bot.commit_and_push = lambda message: self.pushes.append(message)

        self.env = patch.dict(
            os.environ,
            {
                "ISSUE_TITLE": "",
                "ISSUE_NUMBER": "0",
                "ISSUE_USER": "",
                "REPOSITORY": "WZHER/WZHER",
                "DEFAULT_BRANCH": "main",
            },
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        bot.ROOT, bot.STATE_PATH, bot.GAMES_DIR = self.saved
        self.tmp.cleanup()

    def run_issue(self, number: int, title: str, user: str) -> int:
        os.environ.update(
            {
                "ISSUE_NUMBER": str(number),
                "ISSUE_TITLE": title,
                "ISSUE_USER": user,
            }
        )
        return bot.main()

    def state(self) -> dict:
        return load_state(self.state_path)

    def test_full_move_and_new_game_flow(self):
        self.assertEqual(self.run_issue(1, "象棋|走棋|炮二平五|0", "alice"), 0)
        state = self.state()
        self.assertEqual(len(state["moves"]), 1)
        self.assertEqual(state["turn"], "black")
        self.assertEqual(state["leaderboard"], {"alice": 1})
        self.assertIn("炮二平五", self.pushes[0])

        # 同一人不能连走
        self.assertEqual(self.run_issue(2, "象棋|走棋|马8进7|1", "alice"), 0)
        self.assertEqual(len(self.state()["moves"]), 1)
        self.assertIn("不能连续走两步", self.comments[-1][1])

        # 手数过期
        self.assertEqual(self.run_issue(3, "象棋|走棋|车九进一|0", "bob"), 0)
        self.assertEqual(len(self.state()["moves"]), 1)
        self.assertIn("局面已经变化", self.comments[-1][1])

        # 换人走黑方
        self.assertEqual(self.run_issue(4, "象棋|走棋|马8进7|1", "bob"), 0)
        self.assertEqual(len(self.state()["moves"]), 2)
        self.assertEqual(self.state()["turn"], "red")

        # 重复处理同一个 Issue 不会再落子
        self.assertEqual(self.run_issue(1, "象棋|走棋|炮二平五|0", "alice"), 0)
        self.assertEqual(len(self.state()["moves"]), 2)
        self.assertIn("已经处理过", self.comments[-1][1])

        # 非房主不能在对局中开新局
        self.assertEqual(self.run_issue(5, "象棋|新局", "bob"), 0)
        self.assertIn("只有房主", self.comments[-1][1])
        self.assertEqual(self.state()["game_no"], 1)

        # 房主可以开新局，旧局归档
        self.assertEqual(self.run_issue(6, "象棋|新局", "WZHER"), 0)
        state = self.state()
        self.assertEqual(state["game_no"], 2)
        self.assertEqual(state["moves"], [])
        self.assertEqual(state["leaderboard"], {"alice": 1, "bob": 1})
        self.assertTrue((self.games_dir / "game-0001.json").exists())
        self.assertIn("开新局", self.pushes[-1])

    def test_unknown_title(self):
        self.assertEqual(self.run_issue(9, "随便聊聊", "alice"), 0)
        self.assertIn("无法识别", self.comments[-1][1])
        self.assertEqual(self.state()["moves"], [])


if __name__ == "__main__":
    unittest.main()
