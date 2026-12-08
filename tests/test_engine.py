import json
import tempfile
import unittest
from pathlib import Path

from engine.board import (
    BLACK,
    RED,
    Board,
    Move,
    repetition_draw,
)
from engine.game import (
    MoveError,
    archive_game,
    load_state,
    new_state,
    play_move,
    save_state,
    start_new_game,
)
from engine.notation import move_notation, notation_map


EMPTY_ROWS = ["........."] * 8


def make_board(top: str, bottom: str, turn: str = RED) -> Board:
    return Board.from_lines([top] + EMPTY_ROWS + [bottom], turn)


class RuleTests(unittest.TestCase):
    def test_initial_legal_move_count(self):
        board = Board()
        self.assertEqual(len(board.legal_moves()), 44)

    def test_perft_depth_two(self):
        board = Board()
        total = 0
        for move in board.legal_moves():
            child = board.copy()
            child.apply(move)
            total += len(child.legal_moves())
        self.assertEqual(total, 1920)

    def test_horse_leg_is_blocked(self):
        board = make_board("...k.....", ".H.PK....")
        board.grid[8][1] = "P"  # 马腿
        moves = {(m.tr, m.tc) for m in board.legal_moves() if (m.fr, m.fc) == (9, 1)}
        # 马腿在 (8,1)，向上跳的两步被挡住
        self.assertNotIn((7, 2), moves)
        self.assertNotIn((7, 0), moves)
        self.assertIn((8, 3), moves)

    def test_elephant_eye_is_blocked(self):
        board = make_board("...k.....", "..E.PK...")
        board.grid[8][3] = "P"  # 象眼
        moves = {(m.tr, m.tc) for m in board.legal_moves() if (m.fr, m.fc) == (9, 2)}
        # 象眼在 (8,3)，不能飞到 (7,4)
        self.assertNotIn((7, 4), moves)
        self.assertIn((7, 0), moves)

    def test_elephant_cannot_cross_river(self):
        board = make_board("...k.....", "....K....")
        board.grid[5][2] = "E"
        moves = {
            (m.tr, m.tc)
            for m in board.legal_moves()
            if (m.fr, m.fc) == (5, 2)
        }
        self.assertTrue(moves)
        self.assertTrue(all(r >= 5 for r, _ in moves))

    def test_cannon_needs_screen(self):
        board = make_board("...k.....", "....K....")
        board.grid[7][1] = "C"
        board.grid[5][1] = "P"
        board.grid[3][1] = "p"
        moves = {(m.tr, m.tc) for m in board.legal_moves() if (m.fr, m.fc) == (7, 1)}
        self.assertIn((3, 1), moves)

        board.grid[5][1] = "."
        moves = {(m.tr, m.tc) for m in board.legal_moves() if (m.fr, m.fc) == (7, 1)}
        self.assertNotIn((3, 1), moves)

    def test_pawn_sideways_only_after_river(self):
        board = make_board("...k.....", "....K....")
        board.grid[4][4] = "P"
        moves = {(m.tr, m.tc) for m in board.legal_moves() if (m.fr, m.fc) == (4, 4)}
        self.assertIn((4, 3), moves)
        self.assertIn((3, 4), moves)

        board.grid[4][4] = "."
        board.grid[6][4] = "P"
        moves = {(m.tr, m.tc) for m in board.legal_moves() if (m.fr, m.fc) == (6, 4)}
        self.assertNotIn((6, 3), moves)
        self.assertIn((5, 4), moves)

    def test_flying_general(self):
        board = make_board("....k....", "....K....")
        self.assertTrue(board.is_in_check(RED))
        self.assertTrue(board.is_in_check(BLACK))
        red_king_moves = {
            (m.tr, m.tc)
            for m in board.legal_moves()
            if (m.fr, m.fc) == (9, 4)
        }
        self.assertIn((9, 3), red_king_moves)
        self.assertNotIn((8, 4), red_king_moves)

    def test_advisor_stays_in_palace(self):
        board = make_board("...k.....", "...AK....")
        moves = {(m.tr, m.tc) for m in board.legal_moves() if (m.fr, m.fc) == (9, 3)}
        self.assertIn((8, 4), moves)
        self.assertNotIn((8, 2), moves)

    def test_checkmate(self):
        board = make_board("....k....", "r...K...r")
        status = board.status()
        self.assertTrue(status.over)
        self.assertEqual(status.winner, BLACK)
        self.assertEqual(status.reason, "checkmate")

    def test_cannot_leave_own_king_in_check(self):
        board = make_board("....k....", "r...K...r")
        self.assertEqual(board.legal_moves(), [])


class NotationTests(unittest.TestCase):
    def setUp(self):
        self.board = Board()
        self.by_coord = {
            (m.fr, m.fc, m.tr, m.tc): m for m in self.board.legal_moves()
        }

    def notation(self, coord):
        return move_notation(self.board.grid, self.by_coord[coord])

    def test_red_openings(self):
        self.assertEqual(self.notation((7, 7, 7, 4)), "炮二平五")
        self.assertEqual(self.notation((9, 1, 7, 2)), "马八进七")
        self.assertEqual(self.notation((9, 0, 8, 0)), "车九进一")
        self.assertEqual(self.notation((9, 3, 8, 4)), "仕六进五")
        self.assertEqual(self.notation((9, 2, 7, 4)), "相七进五")
        self.assertEqual(self.notation((6, 0, 5, 0)), "兵九进一")

    def test_black_openings(self):
        board = Board()
        board.turn = BLACK
        by_coord = {(m.fr, m.fc, m.tr, m.tc): m for m in board.legal_moves()}

        def notation(coord):
            return move_notation(board.grid, by_coord[coord])

        self.assertEqual(notation((0, 7, 2, 6)), "马8进7")
        self.assertEqual(notation((2, 7, 2, 4)), "炮8平5")
        self.assertEqual(notation((3, 0, 4, 0)), "卒1进1")
        self.assertEqual(notation((0, 0, 1, 0)), "车1进1")

    def test_disambiguation(self):
        board = make_board("...k.....", "....K....")
        board.grid[7][4] = "R"
        board.grid[5][4] = "R"
        board.grid[9][4] = "K"
        moves = board.legal_moves()
        by_coord = {(m.fr, m.fc, m.tr, m.tc): m for m in moves}
        self.assertEqual(move_notation(board.grid, by_coord[(5, 4, 4, 4)]), "前车进一")
        self.assertEqual(move_notation(board.grid, by_coord[(7, 4, 6, 4)]), "后车进一")
        self.assertEqual(move_notation(board.grid, by_coord[(5, 4, 5, 3)]), "前车平六")

    def test_multi_file_pawn_disambiguation(self):
        # 两条纵线上各有两个兵：四字记谱会重名，自动改用五字记谱。
        board = Board.from_lines(
            [
                "....k....",
                "..P.....P",
                ".........",
                ".........",
                ".........",
                ".........",
                "..P.....P",
                "...K.....",
                ".........",
                ".........",
            ],
            RED,
        )
        names = notation_map(board.grid, board.legal_moves())
        self.assertIn("前兵七进一", names)
        self.assertIn("前兵一进一", names)
        self.assertIn("后兵七进一", names)
        self.assertIn("后兵一进一", names)
        self.assertEqual(len(names), len(board.legal_moves()))

    def test_all_initial_notations_unique(self):
        names = notation_map(self.board.grid, self.board.legal_moves())
        self.assertEqual(len(names), 44)


class RepetitionTests(unittest.TestCase):
    def test_user_example_is_not_a_draw(self):
        # 局面 1、1、2、2、1 这种“累计三次”不算和
        self.assertFalse(repetition_draw(["P1", "P1", "P2", "P2", "P1"]))

    def test_three_in_a_row_is_a_draw(self):
        history = ["P1", "a", "b", "c", "P1", "d", "e", "f", "P1"]
        self.assertTrue(repetition_draw(history))

    def test_three_but_not_consecutive_is_not_a_draw(self):
        history = ["P1", "a", "b", "c", "P1", "d", "e", "f", "P2"]
        self.assertFalse(repetition_draw(history))


class GameTests(unittest.TestCase):
    def test_horse_shuffle_draw_after_eight_plies(self):
        state = new_state()
        sequence = [
            ("马八进七", "red_user"),
            ("马8进7", "black_user"),
            ("马七退八", "red_user"),
            ("马7退8", "black_user"),
            ("马八进七", "red_user"),
            ("马8进7", "black_user"),
            ("马七退八", "red_user"),
            ("马7退8", "black_user"),
        ]
        result = None
        for i, (notation, user) in enumerate(sequence, start=1):
            result = play_move(state, notation, user, i, owner="WZHER")
        self.assertIsNotNone(result)
        self.assertEqual(state["result"]["type"], "draw")
        self.assertEqual(state["result"]["reason"], "repetition")
        self.assertEqual(len(state["moves"]), 8)

    def test_illegal_move_raises(self):
        state = new_state()
        with self.assertRaises(MoveError):
            play_move(state, "帅五进二", "red_user", 1, owner="WZHER")

    def test_leaderboard_excludes_owner(self):
        state = new_state()
        play_move(state, "炮二平五", "WZHER", 1, owner="WZHER")
        play_move(state, "马8进7", "someone", 2, owner="WZHER")
        self.assertEqual(state["leaderboard"], {"someone": 1})

    def test_state_round_trip(self):
        state = new_state()
        play_move(state, "炮二平五", "alice", 7, owner="WZHER")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            save_state(path, state)
            loaded = load_state(path)
        self.assertEqual(loaded, state)
        self.assertEqual(loaded["moves"][0]["notation"], "炮二平五")

    def test_new_game_keeps_leaderboard_and_increments(self):
        state = new_state()
        play_move(state, "炮二平五", "alice", 1, owner="WZHER")
        fresh = start_new_game(state)
        self.assertEqual(fresh["game_no"], 2)
        self.assertEqual(fresh["leaderboard"], {"alice": 1})
        self.assertEqual(fresh["moves"], [])
        self.assertEqual(fresh["turn"], RED)

    def test_archive_game(self):
        state = new_state()
        play_move(state, "炮二平五", "alice", 1, owner="WZHER")
        with tempfile.TemporaryDirectory() as tmp:
            path = archive_game(state, tmp)
            self.assertTrue(path.exists())
            payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["game_no"], 1)
        self.assertEqual(len(payload["moves"]), 1)
        self.assertTrue(state["archived"])


if __name__ == "__main__":
    unittest.main()
