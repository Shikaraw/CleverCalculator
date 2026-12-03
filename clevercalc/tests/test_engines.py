"""三个计算引擎的回归测试(合并后必须与原三个子项目行为一致)。

运行:
    python -m clevercalc.tests.test_engines
或
    python clevercalc/tests/test_engines.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import sympy  # noqa: E402
from sympy import Symbol  # noqa: E402

from clevercalc.core import matrix_engine, ode_engine  # noqa: E402
from clevercalc.core.calculus_engine import compute as calc_compute  # noqa: E402
from clevercalc.core.errors import CalcError, TooComplexError  # noqa: E402
from clevercalc.core.ode_engine import compute as ode_compute  # noqa: E402

PASS = 0
FAIL = 0
FAILED: list[str] = []


def ok(label: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILED.append(label)
        print(f"  FAIL  {label}  {detail}")


def expect_ok(label: str, raw: str, contains: str | None = None) -> str | None:
    try:
        out = calc_compute(raw)
    except Exception as exc:  # noqa: BLE001
        ok(label, False, f"计算 {raw!r} 抛异常 {exc!r}")
        return None
    if contains is not None and contains not in out:
        ok(label, False, f"输出 {out!r} 不含 {contains!r}")
        return out
    ok(label, True)
    return out


def expect_err(label: str, raw: str, msg_part: str | None = None) -> None:
    try:
        out = calc_compute(raw)
        ok(label, False, f"未报错, 得到 {out!r}")
    except CalcError as exc:
        ok(label, msg_part is None or msg_part in str(exc), f"错误 {exc!r} 不含 {msg_part!r}")
    except TooComplexError as exc:
        ok(label, False, f"期望格式错误, 得到复杂错误 {exc!r}")


def expect_complex(label: str, raw: str) -> None:
    try:
        out = calc_compute(raw)
        ok(label, False, f"未报复杂错误, 得到 {out!r}")
    except TooComplexError:
        ok(label, True)
    except CalcError as exc:
        ok(label, False, f"期望复杂错误, 得到 {exc!r}")


def check_matrix(label: str, expr: str, expect: str | None = None, *,
                 kind: str | None = None, is_matrix: bool | None = None,
                 label_text: str | None = None, judge: str | None = None,
                 error: type | None = None) -> None:
    try:
        res = matrix_engine.compute(expr)
        err = None
    except (CalcError, TooComplexError) as exc:  # noqa: BLE001
        res, err = None, exc
    if error is not None:
        ok(label, err is not None and isinstance(err, error),
           f"期望 {error.__name__}, 实际 {'无异常' if err is None else type(err).__name__}")
        return
    if err is not None:
        ok(label, False, f"抛异常 {err!r}")
        return
    if expect is not None and expect not in res.text:
        ok(label, False, f"{res.text!r} 不含 {expect!r}")
        return
    if kind is not None and res.kind != kind:
        ok(label, False, f"kind={res.kind!r}")
        return
    if is_matrix is not None and res.is_matrix != is_matrix:
        ok(label, False, f"is_matrix={res.is_matrix}")
        return
    if label_text is not None and res.label != label_text:
        ok(label, False, f"label={res.label!r}")
        return
    if judge is not None and res.judge_result != judge:
        ok(label, False, f"judge={res.judge_result!r}")
        return
    ok(label, True)


# ================================================================= 微积分

def test_calculus() -> None:
    print("== 微积分引擎 ==")
    expect_ok("加法", "2+3", "5")
    expect_ok("幂", "2^10", "1024")
    expect_ok("π", "2*pi", "2*pi")
    expect_ok("e", "e**2", "exp(2)")
    expect_ok("阶乘", "5!", "120")
    expect_ok("百分号", "50%", "1/2")
    expect_ok("绝对值", "|x|", "Abs(x)")
    expect_ok("嵌套绝对值", "||x|-1|", "Abs(Abs(x) - 1)")
    expect_ok("ln", "ln(e)", "1")
    expect_ok("lg", "lg(100)", "2")
    expect_ok("log底数", "log(8, 2)", "3")
    expect_ok("sec", "sec(0)", "1")
    expect_ok("csc", "csc(pi/2)", "1")
    expect_ok("cot", "cot(pi/4)", "1")
    expect_ok("∫sec²", "∫(sec(x)**2, x)", "tan(x)")
    expect_ok("sinx缩写", "sinx", "sin(x)")
    expect_ok("tanz缩写", "tanz", "tan(z)")
    expect_ok("cosx缩写", "cosx", "cos(x)")
    expect_ok("2sinx缩写", "2sinx", "2*sin(x)")
    expect_ok("sin2缩写", "sin2", "sin(2)")
    expect_ok("lnx缩写", "lnx", "log(x)")
    expect_ok("lgx缩写", "lgx", "log(10)")
    expect_ok("sqrtx缩写", "sqrtx", "sqrt(x)")
    expect_ok("x*y*sinx", "x*y*sinx", "x*y*sin(x)")
    expect_ok("隐式乘法仍有效", "2x+xy", "x*(y + 2)")
    expect_ok("√2", "√2", "sqrt(2)")
    out = expect_ok("二重积分缩写", "∫∫(x+sinx+y**2+tanz, x, 0, pi/2, y, 1, 2)", "tan(z)")
    if out:
        ok("无隐式乘法拆分", "i*n*s" not in out and "a*n*t" not in out, out)
    expect_ok("隐式乘法", "2x+1", "2*x + 1")
    expect_ok("中括号", "[x+1]*[x-1]", "x**2 - 1")
    expect_ok("大括号", "{x+1}*{x-1}", "x**2 - 1")
    expect_ok("根号", "√(4)", "2")
    expect_ok("上标", "x²+x³", "x**2*(x + 1)")
    expect_ok("希腊变量", "theta+alpha", "alpha + theta")
    expect_ok("化简", "x**2+2*x+1", "x**2 + 2*x + 1")

    expect_ok("不定积分", "∫(x**2, x)", "x**3/3")
    expect_ok("不定积分sin", "∫(sin(x), x)", "-cos(x)")
    expect_ok("不定积分e", "∫(exp(x), x)", "exp(x)")
    expect_ok("定积分", "∫(x**2, x, 0, 1)", "1/3")
    expect_ok("定积分负", "∫(sin(x), x, 0, pi)", "2")
    expect_ok("定积分e^-x²", "∫(exp(-x**2), x, 0, 1)", "0.746824132812")
    expect_ok("二重", "∫∫(x*y, x, 0, 1, y, 0, 1)", "1/4")
    expect_ok("二重函数界", "∫∫(x*y, x, 0, y, y, 0, 1)", "1/8")
    expect_ok("二重复杂", "∫∫(exp(-x**2-y**2), x, -1, 1, y, -1, 1)", "2.23098514140")
    expect_ok("三重", "∫∫∫(x*y*z, x, 0, 1, y, 0, 1, z, 0, 1)", "1/8")
    expect_ok("三重函数界", "∫∫∫(x*y*z, x, 0, y, y, 0, z, z, 0, 1)", "1/48")
    expect_ok("一阶导", "d(x**3, x)", "3*x**2")
    expect_ok("二阶导", "d(x**4, x, 2)", "12*x**2")
    expect_ok("三阶导sin", "d(sin(x), x, 3)", "-cos(x)")
    expect_ok("多元导", "d(x*y**2, y)", "2*x*y")

    expect_err("空输入", "", "表达式为空")
    expect_err("括号不全", "∫(x**2, x, 0, 1", "括号不全")
    expect_err("多余括号", "x+1)", "括号不全")
    expect_err("缺被积函数", "∫(, x)", "缺少被积函数")
    expect_err("定积分缺上下限", "∫(x**2, x, 0)", "定积分格式不正确")
    expect_err("二重缺参数", "∫∫(x*y, x, 0, 1)", "二重积分")
    expect_err("未填占位符", "∫(x**2, 〔下限〕, 〔上限〕)", "缺少下限")
    expect_ok("积分组合", "∫(x, x)+1", "x**2/2 + 1")
    expect_ok("exp(定积分)", "exp(∫(x, x, 0, 1))", "exp(1/2)")
    expect_err("绝对值不配对", "|x", "不配对")
    expect_err("恶意_下划线", "__import__('os')", "不支持的字符")
    expect_err("恶意属性", "x.__class__", "不支持的字符")
    expect_err("等号", "x=2", "不支持的字符")
    expect_err("冒号", "x:2", "不支持的字符")
    expect_err("求导格式", "d(x**2)", "求导格式不正确")
    expect_err("求导阶数", "d(x**2, x, 0)", "正整数")
    expect_err("求导非整数", "d(x**2, x, 2.5)", "整数")
    expect_err("求导非数字", "d(x**2, x, 阶数)", "不支持的字符")
    expect_err("多个积分", "∫(x, x)+∫(x, x)", "一次只能计算")
    expect_ok("Fresnel可求", "∫(sin(x**2), x, 0, 1)", "0.31026830")
    expect_ok("e^-x²不定(erf)", "∫(exp(-x**2), x)", "erf(x)")
    expect_ok("Si函数", "∫(sin(x)/x, x)", "Si(x)")
    expect_complex("x^x不定", "∫(x**x, x)")


# ================================================================= 矩阵

def test_matrix() -> None:
    print("== 矩阵引擎 ==")
    check_matrix("矩阵字面量", "[[1,2],[3,4]]", is_matrix=True)
    check_matrix("矩阵加法", "[[1,2],[3,4]] + [[1,1],[1,1]]", "[[2, 3], [4, 5]]", is_matrix=True)
    check_matrix("数乘", "2*[[1,2],[3,4]]", "[[2, 4], [6, 8]]", is_matrix=True)
    check_matrix("矩阵乘法", "[[1,2],[3,4]] * [[1,0],[0,1]]", "[[1, 2], [3, 4]]", is_matrix=True)
    check_matrix("矩阵幂", "[[1,2],[3,4]]^2", "[[7, 10], [15, 22]]", is_matrix=True)
    check_matrix("非方阵", "[[1,2]]", is_matrix=True)
    check_matrix("1x2 相加", "[[1,2]] + [[3,4]]", "[[4, 6]]", is_matrix=True)

    check_matrix("行列式", "det([[1,2],[3,4]])", "结果 = -2")
    check_matrix("|A| 行列式", "|[[1,2],[3,4]]|", "结果 = -2")
    check_matrix("转置", "transpose([[1,2],[3,4]])", "[[1, 3], [2, 4]]", is_matrix=True)
    check_matrix("逆矩阵", "inverse([[1,2],[3,4]])", "[[-2, 1], [3/2, -1/2]]", is_matrix=True)
    check_matrix("伴随", "adjugate([[1,2],[3,4]])", "[[4, -2], [-3, 1]]", is_matrix=True)
    check_matrix("秩", "rank([[1,2],[2,4]])", "结果 = 1")
    check_matrix("迹", "trace([[1,2],[3,4]])", "结果 = 5")

    check_matrix("对角化", "diag([[2,1],[1,2]])", "D = [[1, 0], [0, 3]]")
    check_matrix("特征值", "eigenval([[2,1],[1,2]])", "特征值")
    check_matrix("特征向量", "eigenvect([[2,1],[1,2]])", "特征向量")

    check_matrix("余子式", "minor([[1,2],[3,4]], 1, 2)", "结果 = 3")
    check_matrix("代数余子式", "cofactor([[1,2],[3,4]], 1, 2)", "结果 = -3")
    check_matrix("顺序主子式1", "leading_minor([[2,1],[1,2]], 1)", "结果 = 2")
    check_matrix("顺序主子式2", "leading_minor([[2,1],[1,2]], 2)", "结果 = 3")
    check_matrix("行阶梯形", "echelon([[1,2],[3,4]])", "[[1, 2], [0, -2]]", is_matrix=True)
    check_matrix("行最简形", "rref([[1,2],[3,4]])", "[[1, 0], [0, 1]]", is_matrix=True)
    check_matrix("二次型", "quadratic([[2,1],[1,2]])", "x1**2")
    check_matrix("标准形", "standard([[2,1],[1,2]])", "标准形")
    check_matrix("规范形", "normal([[2,1],[1,2]])", "规范形")

    check_matrix("交换行", "swap([[1,2],[3,4]], 1, 2)",
                 kind="transform", label_text=r"r_1 \leftrightarrow r_2",
                 is_matrix=True, expect="[[3, 4], [1, 2]]")
    check_matrix("交换列", "swapc([[1,2],[3,4]], 1, 2)",
                 kind="transform", label_text=r"c_1 \leftrightarrow c_2",
                 is_matrix=True, expect="[[2, 1], [4, 3]]")
    check_matrix("行乘k", "mulrow([[1,2],[3,4]], 2, 3)",
                 kind="transform", label_text=r"r_2 \times 3", expect="[[1, 2], [9, 12]]")
    check_matrix("列乘k", "mulcol([[1,2],[3,4]], 1, -1)",
                 kind="transform", label_text=r"c_1 \times -1", expect="[[-1, 2], [-3, 4]]")
    check_matrix("行加k倍", "addrow([[1,2],[3,4]], 2, 2, 1)",
                 kind="transform", label_text=r"r_2 + 2 \, r_1", expect="[[1, 2], [5, 8]]")
    check_matrix("列加k倍", "addcol([[1,2],[3,4]], 2, 1, 1)",
                 kind="transform", label_text=r"c_2 + 1 \, c_1", expect="[[1, 3], [3, 7]]")
    check_matrix("乘0报错", "mulrow([[1,2],[3,4]], 1, 0)", error=CalcError)
    check_matrix("下标越界", "swap([[1,2],[3,4]], 1, 5)", error=CalcError)
    check_matrix("余子式小数行报错", "minor([[1,2],[3,4]], 1.5, 1)", error=CalcError)
    check_matrix("余子式小数列报错", "cofactor([[1,2],[3,4]], 1, 2.5)", error=CalcError)
    check_matrix("顺序主子式小数报错", "leading_minor([[1,2],[3,4]], 1.5)", error=CalcError)
    check_matrix("swap 小数报错", "swap([[1,2],[3,4]], 1.5, 2)", error=CalcError)
    check_matrix("swapc 小数报错", "swapc([[1,2],[3,4]], 1, 2.0)", error=CalcError)
    check_matrix("addrow 小数报错", "addrow([[1,2],[3,4]], 2.5, 1, 1)", error=CalcError)

    check_matrix("可逆", "invertible([[1,2],[3,4]])", kind="judge", judge="可逆")
    check_matrix("不可逆", "invertible([[1,2],[2,4]])", kind="judge", judge="不可逆")
    check_matrix("对称", "symmetric([[1,2],[2,1]])", kind="judge", judge="对称矩阵")
    check_matrix("反对称", "symmetric([[0,1],[-1,0]])", kind="judge", judge="反对称矩阵")
    check_matrix("不对称", "symmetric([[1,2],[3,4]])", kind="judge", judge="不对称矩阵")
    check_matrix("正交", "orthogonal([[0,1],[1,0]])", kind="judge", judge="正交矩阵")
    check_matrix("不正交", "orthogonal([[1,2],[3,4]])", kind="judge", judge="不正交")
    check_matrix("正定", "posdef([[2,1],[1,2]])", kind="judge", judge="正定矩阵")
    check_matrix("半正定", "posdef([[1,0],[0,0]])", kind="judge", judge="半正定矩阵")
    check_matrix("不正定", "posdef([[-1,0],[0,-1]])", kind="judge", judge="不正定")
    check_matrix("线性相关", "dependent([[1,2],[2,4]])", kind="judge", judge="线性相关")
    check_matrix("线性无关", "dependent([[1,2],[3,4]])", kind="judge", judge="线性无关")
    check_matrix("等价", "equivalent([[1,0],[0,0]], [[1,1],[0,0]])", kind="judge", judge="等价")
    check_matrix("不等价", "equivalent([[1,0],[0,1]], [[1,1],[0,0]])", kind="judge", judge="不等价")
    check_matrix("相似", "similar([[1,0],[0,1]], [[1,0],[0,1]])", kind="judge", judge="相似")
    # 回归:相似矩阵的变换矩阵 P 不同,不能直接比较 (P,J) 元组
    check_matrix("相似(不同特征向量)", "similar([[2,1],[1,2]], [[1,0],[0,3]])",
                 kind="judge", judge="相似")
    # 同特征多项式但约当块不同(2+0 vs 1+1),不能判相似
    check_matrix("不相似(约当块不同)", "similar([[1,1],[0,1]], [[1,0],[0,1]])",
                 kind="judge", judge="不相似(约当标准形不同)")
    check_matrix("合同", "congruent([[1,0],[0,-1]], [[2,0],[0,-3]])", kind="judge", judge="合同")
    # 回归:重特征值必须按重数展开,否则 2 阶单位阵会被算成正惯性 1
    check_matrix("合同(重特征值)", "congruent([[2,1],[1,2]], [[1,0],[0,1]])",
                 kind="judge", judge="合同")
    check_matrix("不合同(惯性不同)", "congruent([[1,0],[0,1]], [[1,0],[0,-1]])",
                 kind="judge", judge="不合同")
    check_matrix("≅ 等价", "[[1,0],[0,0]] ≅ [[1,1],[0,0]]", kind="judge", judge="等价")

    check_matrix("符号加", "A + B", expect="A + B")
    check_matrix("符号幂", "A**2", expect="A**2")
    check_matrix("符号数乘", "2*A", expect="2*A")
    check_matrix("符号转置", "transpose(A)", expect="A.T")
    check_matrix("符号矩阵变换报错", "swap(A, 1, 2)", error=CalcError)
    check_matrix("符号矩阵判断报错", "invertible(A)", error=CalcError)
    check_matrix("单位阵", "eye(3)", is_matrix=True,
                 expect="[[1, 0, 0], [0, 1, 0], [0, 0, 1]]")
    check_matrix("空输入", "", error=CalcError)
    check_matrix("占位符未填", "det(〔矩阵〕)", error=CalcError)
    check_matrix("括号不全", "[[1,2],[3,4]] +", error=CalcError)
    check_matrix("奇异求逆", "inverse([[1,2],[2,4]])", error=CalcError)


# ================================================================= 微分方程

Y = Symbol("y")


def _ode_raw(raw: str):
    s, dep = ode_engine._clean(raw)
    lhs, rhs = s.split("=") if "=" in s else (s, "0")
    e = ode_engine._expr_of(lhs) - ode_engine._expr_of(rhs)
    xx = ode_engine._determine_indep(e, Y)
    if xx.name != "x":
        e = e.subs(Symbol("x"), xx)
    return s, e, xx


def _verify_substitution(raw: str) -> bool:
    _s, e, xx = _ode_raw(raw)
    k, a, b, _ = ode_engine._solve_ode(Y, xx, e, ode_engine._Consts())
    if k != "explicit":
        return True
    if Symbol("u") in e.free_symbols:
        e = e.subs(Symbol("u"), Y / xx)
    try:
        return sympy.simplify(e.subs(Y, a).doit()) == 0
    except Exception:  # noqa: BLE001
        return False


def test_ode() -> None:
    print("== 微分方程引擎 ==")
    first = [
        "y'=2*x", "y'=y/x", "y'=x+y", "y'+2*x*y=x", "y'=y**2",
        "y'=x*(y-1)", "y'=y/x+x**2/y", "y'=(x+y)**2", "y'=x/y",
        "y'=y**2+1", "y'+y=exp(x)", "y'=u**2+1", "y'=(x+y)/(x-y)",
        "y'=(2*x+y-1)/(x-2*y+1)", "y'=x*y",
    ]
    for raw in first:
        ok(f"一阶 {raw}", _verify_substitution(raw))
    higher = [
        "y''+3*y'+2*y=0", "y''-2*y'+5*y=0", "y''+y'=0", "y''=6*x",
        "y''+y=sin(x)", "y''-2*y'+y=exp(x)", "y''-2*y'+y=x*exp(x)",
        "y''+2*y'+y=cos(x)", "y''+4*y=sin(2*x)", "y''+y=exp(x)",
        "y''-2*y'+y=cos(2*x)", "y''=x**2+1",
        "x**2*y''-2*x*y'+2*y=0", "x**2*y''-2*x*y'+2*y=x**2",
        "x**3*y'''+x**2*y''-2*x*y'+2*y=0",
    ]
    for raw in higher:
        ok(f"高阶 {raw}", _verify_substitution(raw))

    r = ode_compute("y'=y", ["y|x=0=1"])
    ok("一阶条件特解", "特解" in r and "exp(x)" in r, r)
    r = ode_compute("y''+y=0", ["y|x=0=1", "y'|x=0=0"])
    ok("二阶双条件特解", "cos(x)" in r and "C" not in r.split("cos(x)")[0], r)
    r = ode_compute("y''+y=0", ["y|x=0=1"])
    ok("条件不足保留常数", "提示" in r and "C" in r, r)
    r = ode_compute("y'=y", ["y'(0)=2"])
    ok("括号形式条件", "2*exp(x)" in r, r)
    try:
        ode_compute("y'=y", ["z|x=0=1"])
        ok("条件因变量不符报错", False)
    except CalcError as exc:
        ok("条件因变量不符报错", "不一致" in str(exc), str(exc))

    r = ode_compute("z'=2*t*z", ["z|t=0=1"])
    ok("z 对 t 求解", "exp(t**2)" in r and "z = " in r, r)

    r = ode_compute("2+3*4")
    ok("普通计算", "14" in r, r)
    r = ode_compute("∫(x**2, x, 0, 1)")
    ok("定积分", "1/3" in r, r)
    r = ode_compute("d(x**4, x, 2)")
    ok("求导", "12*x**2" in r, r)

    try:
        ode_compute("y''+3*y'+2*y")
        ok("无等号方程", True)
    except CalcError as exc:
        ok("无等号方程", False, str(exc))
    try:
        ode_compute("y'=x**2 + y**3")
        ok("非线性方程抛错", False)
    except (CalcError, TooComplexError):
        ok("非线性方程抛错", True)
    try:
        ode_compute("∫(x**x, x)")
        ok("过于复杂", False)
    except TooComplexError:
        ok("过于复杂", True)
    try:
        ode_compute("y'|x=0=1")
        ok("非法竖线输入抛错", False)
    except CalcError:
        ok("非法竖线输入抛错", True)


def main() -> int:
    test_calculus()
    test_matrix()
    test_ode()
    print(f"\n{'-' * 46}\n通过 {PASS} 项, 失败 {FAIL} 项")
    if FAILED:
        print("失败列表:", FAILED)
        return 1
    print("ALL ENGINE TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
