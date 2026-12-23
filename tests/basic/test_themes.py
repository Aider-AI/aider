import unittest

from aider.args import get_parser
from aider.themes import THEMES, apply_theme


class TestThemes(unittest.TestCase):
    def parse(self, *argv):
        parser = get_parser([], None)
        args = parser.parse_args(list(argv))
        apply_theme(args, parser)
        return args

    def test_theme_sets_colors(self):
        args = self.parse("--theme", "high-contrast")
        for option, value in THEMES["high-contrast"].items():
            self.assertEqual(getattr(args, option), value, option)

    def test_explicit_color_wins_even_when_equal_to_the_default(self):
        args = self.parse("--theme", "light", "--user-input-color", "#00cc00")
        self.assertEqual(args.user_input_color, "#00cc00")
        self.assertEqual(args.tool_error_color, "red")

    def test_no_color(self):
        self.assertFalse(self.parse("--theme", "no-color").pretty)

    def test_no_theme_changes_nothing(self):
        self.assertEqual(self.parse().code_theme, "default")


if __name__ == "__main__":
    unittest.main()
