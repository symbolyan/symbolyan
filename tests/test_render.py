import unittest

from engine.game import new_state
from engine.render import render_readme


class RenderTests(unittest.TestCase):
    def test_readme_credits_reference_and_links_target_repo(self):
        readme = render_readme(
            new_state(), "symbolyan/symbolyan", "symbolyan", "abc123"
        )
        self.assertIn("# symbolyan 的社区象棋", readme)
        self.assertIn("https://github.com/timburgan/timburgan", readme)
        self.assertIn("https://github.com/symbolyan/symbolyan/issues/new", readme)
        self.assertIn("炮二平五", readme)
        self.assertNotIn("h2e2", readme)
        self.assertIn("assets/board.svg?v=abc123", readme)


if __name__ == "__main__":
    unittest.main()
