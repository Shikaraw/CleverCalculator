import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app" / "src" / "main" / "python"))

from engine_api import calculate  # noqa: E402


class EngineApiTest(unittest.TestCase):
    def call(self, mode, expression, conditions="[]"):
        return json.loads(calculate(mode, expression, conditions))

    def test_calculus(self):
        data = self.call("calculus", "∫(x**2, x, 0, 1)")
        self.assertTrue(data["ok"])
        self.assertEqual(data["math"], "1/3")
        self.assertEqual(data["latex"], r"\frac{1}{3}")

    def test_matrix(self):
        data = self.call("matrix", "inverse([[1, 2], [3, 4]])")
        self.assertTrue(data["ok"])
        self.assertIn("[[", data["math"])
        self.assertIn("begin{matrix}", data["latex"])

    def test_ode(self):
        data = self.call("ode", "y''+3*y'+2*y=0")
        self.assertTrue(data["ok"])
        self.assertIn("C", data["math"])
        self.assertIn("e^", data["latex"])

    def test_ode_conditions(self):
        data = self.call("ode", "y'=y", '["y|x=0=1"]')
        self.assertTrue(data["ok"])
        self.assertNotIn("C", data["math"])

    def test_error(self):
        data = self.call("calculus", "1/0")
        self.assertFalse(data["ok"])
        self.assertTrue(data["error"])
        self.assertEqual(data["kind"], "format")

    def test_empty(self):
        data = self.call("calculus", "   ")
        self.assertFalse(data["ok"])
        self.assertEqual(data["kind"], "empty")


if __name__ == "__main__":
    unittest.main()
