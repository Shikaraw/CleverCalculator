"""mathtex 转换/渲染测试:python calculus/test_mathtex.py"""

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent.parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

from calculus.mathtex import tex_to_pixmap, to_math_tex  # noqa: E402

failures = []


def check(label, cond, detail=""):
    print(f"  {'PASS' if cond else 'FAIL'}  {label}  {detail if not cond else ''}")
    if not cond:
        failures.append(label)


print("== 转换 ==")
cases = {
    "x**2+1": "x^{2} + 1",
    "2x": "2x",
    "exp(-x**2)": "e^{-x^{2}}",
    "1/(x+1)": r"\frac{1}{\left(x + 1\right)}",
    "∫(x**2, x)": r"\int x^{2}\, dx",
    "∫(x**2, x, 0, 1)": r"\int_{0}^{1} x^{2}\, dx",
    "∫∫(x*y, x, 0, y, y, 0, 1)": r"\int_{0}^{y}\int_{0}^{1} x\cdot y dx\, dy",
    "d(x**4, x, 2)": r"\frac{d^{2}}{dx^{2}}\left(x^{4}\right)",
    "log(x, 2)": r"\log_{2}\left(x\right)",
    "50%": r"50\%",
    "5!": "5!",
    "|x-1|": r"\left|x - 1\right|",
    "theta+alpha": r"\theta + \alpha",
    # 键盘符号归一化
    "3×4": r"3\cdot 4",
    "x÷2": r"\frac{x}{2}",
    "√(4)": r"\sqrt{4}",
    "[x+1][x-1]": r"\left(x + 1\right)\left(x - 1\right)",
    "x²": "x^{2}",
    "x³+1": "x^{3} + 1",
    "sec(x)": r"\sec\left(x\right)",
    "csc(x)": r"\csc\left(x\right)",
    "cot(x)": r"\cot\left(x\right)",
}
for raw, expected in cases.items():
    got = to_math_tex(raw)
    check(f"转换 {raw}", got == expected, f"got={got!r} want={expected!r}")
check("占位符->None", to_math_tex("∫(x, x, 〔下限〕, 〔上限〕)") is None)
check("空->空串", to_math_tex("") == "")

print("== 渲染 ==")
for tex in [
    "x^{2} + 1", r"\int_{0}^{1} x^{2}\, dx", r"\frac{d^{2}}{dx^{2}}\left(x^{4}\right)",
    r"\frac{1}{\left(x + 1\right)}", r"\left|x - 1\right|", r"e^{-x^{2}}",
    r"\log_{2}\left(x\right)", r"\sqrt{x + 1}", r"\int x^{2}\, dx",
    r"\sec\left(x\right)", r"\csc\left(x\right)", r"\cot\left(x\right)",
]:
    pm = tex_to_pixmap(tex)
    check(f"渲染 {tex[:28]}", pm is not None and not pm.isNull() and pm.width() > 20
          and pm.height() > 20,
          f"got {pm.width()}x{pm.height()}" if pm else "None")

# 回归:$ 包裹必须触发 mathtext 解析 —— 分式渲染高度应显著大于单行文本
pm_frac = tex_to_pixmap(r"\frac{1}{2}")
pm_plain = tex_to_pixmap(r"x+1")
check("分式高度(数学排版)", pm_frac is not None and pm_plain is not None
      and pm_frac.height() > pm_plain.height() * 1.5,
      f"frac={pm_frac.height() if pm_frac else 0} plain={pm_plain.height() if pm_plain else 0}")

print()
if failures:
    print(f"MATHTEX FAILED: {len(failures)} -> {failures}")
    sys.exit(1)
print("ALL MATHTEX TESTS PASSED")
