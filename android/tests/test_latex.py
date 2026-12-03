import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "src" / "main" / "python"))

from latex_util import to_latex  # noqa: E402


class LatexTest(unittest.TestCase):
    def test_fraction(self):
        self.assertEqual(to_latex("1/3"), r"\frac{1}{3}")

    def test_equation(self):
        self.assertEqual(to_latex("y = C₁*exp(-x)"), r"y = C_{1} e^{- x}")
        self.assertEqual(to_latex("y = C1*exp(-x)"), r"y = C_{1} e^{- x}")

    def test_matrix(self):
        tex = to_latex("[[-2, 1], [3/2, -1/2]]")
        self.assertIn(r"\begin{matrix}", tex)

    def test_chinese_falls_back(self):
        self.assertEqual(to_latex("结果 = 1/3"), "")

    def test_garbage_falls_back(self):
        self.assertEqual(to_latex("∫∫∫"), "")


if __name__ == "__main__":
    unittest.main()
