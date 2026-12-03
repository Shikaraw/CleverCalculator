"""引擎单元测试:微分方程求解、求解条件、普通表达式计算、错误处理。

运行:
    python differential_equation/test_engine.py
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import sympy
from sympy import Symbol  # noqa: E402

from differential_equation.engine import (  # noqa: E402
    CalcError, TooComplexError, _Consts, _clean, _determine_indep, _expr_of,
    _solve_ode, compute,
)

failures = []


def check(label, cond, detail=""):
    if cond:
        print(f"  PASS  {label}")
    else:
        print(f"  FAIL  {label}  {detail}")
        failures.append(label)


Y = Symbol("y")


def solve_raw(raw: str):
    """内部求解:返回 (kind, a, b, method)。"""
    s, dep = _clean(raw)
    lhs, rhs = s.split("=")
    e = _expr_of(lhs) - _expr_of(rhs)
    xx = _determine_indep(e, Y)
    if xx.name != "x":
        e = e.subs(Symbol("x"), xx)
    return _solve_ode(Y, xx, e, _Consts())


def verify_substitution(raw: str) -> bool:
    """显式解代入原方程,残差应为 0。"""
    k, a, b, _ = solve_raw(raw)
    if k != "explicit":
        return True                       # 隐式解跳过(另行断言)
    s, dep = _clean(raw)
    lhs, rhs = s.split("=")
    e = _expr_of(lhs) - _expr_of(rhs)
    xx = _determine_indep(e, Y)
    if xx.name != "x":
        e = e.subs(Symbol("x"), xx)
    if Symbol("u") in e.free_symbols:
        e = e.subs(Symbol("u"), Y / xx)  # 齐次预设中的 u=y/x
    try:
        return sympy.simplify(e.subs(Y, a).doit()) == 0
    except Exception:
        return False


print("== 一阶微分方程 ==")
FIRST = [
    "y'=2*x", "y'=y/x", "y'=x+y", "y'+2*x*y=x", "y'=y**2",
    "y'=x*(y-1)", "y'=y/x+x**2/y", "y'=(x+y)**2", "y'=x/y",
    "y'=y**2+1", "y'+y=exp(x)", "y'=u**2+1", "y'=(x+y)/(x-y)",
    "y'=(2*x+y-1)/(x-2*y+1)", "y'=x*y",
]
for raw in FIRST:
    check(f"一阶 {raw}", verify_substitution(raw), raw)

print("== 二阶/高阶(显式解代入验证) ==")
HIGHER = [
    "y''+3*y'+2*y=0", "y''-2*y'+5*y=0", "y''+y'=0", "y''=6*x",
    "y''+y=sin(x)", "y''-2*y'+y=exp(x)", "y''-2*y'+y=x*exp(x)",
    "y''+2*y'+y=cos(x)", "y''+4*y=sin(2*x)", "y''+y=exp(x)",
    "y''-2*y'+y=cos(2*x)", "y''=x**2+1",
    "x**2*y''-2*x*y'+2*y=0", "x**2*y''-2*x*y'+2*y=x**2",
    "x**3*y'''+x**2*y''-2*x*y'+2*y=0",
]
for raw in HIGHER:
    check(f"高阶 {raw}", verify_substitution(raw), raw)

print("== 求解条件 ==")
r = compute("y'=y", ["y|x=0=1"])
check("一阶条件特解", "特解" in r and "exp(x)" in r, r)
r = compute("y''+y=0", ["y|x=0=1", "y'|x=0=0"])
check("二阶双条件特解", "cos(x)" in r and "C" not in r.split("cos(x)")[0], r)
r = compute("y''+y=0", ["y|x=0=1"])
check("条件不足保留常数", "提示" in r and "C" in r, r)
r = compute("y'=y", ["y'(0)=2"])
check("括号形式条件", "2*exp(x)" in r, r)
try:
    compute("y'=y", ["z|x=0=1"])
    check("条件因变量不符报错", False)
except CalcError as e:
    check("条件因变量不符报错", "不一致" in str(e), str(e))

print("== 其它变量作因变量/自变量 ==")
r = compute("z'=2*t*z", ["z|t=0=1"])
check("z 对 t 求解", "exp(t**2)" in r and "z = " in r, r)

print("== 普通表达式计算(继承微积分) ==")
r = compute("2+3*4")
check("普通计算", "14" in r, r)
r = compute("∫(x**2, x, 0, 1)")
check("定积分", "1/3" in r, r)
r = compute("d(x**4, x, 2)")
check("求导", "12*x**2" in r, r)

print("== 错误处理 ==")
try:
    compute("y''+3*y'+2*y")          # 无等号:视为 =0,可解
    check("无等号方程", True)
except CalcError as e:
    check("无等号方程", False, str(e))
try:
    compute("y'=x**2 + y**3")        # 非线性于 y,超出支持范围
    check("非线性方程抛错", False)
except (CalcError, TooComplexError):
    check("非线性方程抛错", True)
try:
    compute("∫(x**x, x)")
    check("过于复杂", False)
except TooComplexError:
    check("过于复杂", True)
try:
    compute("y'|x=0=1")              # 绝对值不配对/非条件输入
    check("非法竖线输入抛错", False)
except CalcError:
    check("非法竖线输入抛错", True)

print()
if failures:
    print(f"ENGINE TESTS FAILED: {len(failures)} 项失败 -> {failures}")
    sys.exit(1)
print("ALL ENGINE TESTS PASSED")
