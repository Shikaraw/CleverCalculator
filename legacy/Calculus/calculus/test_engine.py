"""引擎单元测试:python -m pytest calculus/test_engine.py 或直接运行本文件。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from calculus.engine import CalcError, TooComplexError, compute


def expect_ok(label, raw, contains=None):
    try:
        out = compute(raw)
        if contains:
            assert contains in out, f"[{label}] 输出 {out!r} 应包含 {contains!r}"
        return out
    except Exception as e:
        raise AssertionError(f"[{label}] 计算 {raw!r} 失败: {e!r}") from e


def expect_err(label, raw, msg_part=None):
    try:
        out = compute(raw)
        raise AssertionError(f"[{label}] 输入 {raw!r} 未报错, 得到 {out!r}")
    except CalcError as e:
        if msg_part and msg_part not in str(e):
            raise AssertionError(f"[{label}] 错误 {e!r} 应包含 {msg_part!r}") from e
    except TooComplexError as e:
        raise AssertionError(f"[{label}] 期望格式错误, 却得到复杂错误: {e!r}") from e
    except Exception as e:
        raise AssertionError(f"[{label}] 异常类型错误: {e!r}") from e


def expect_complex(label, raw):
    try:
        out = compute(raw)
        raise AssertionError(f"[{label}] 输入 {raw!r} 未报复杂错误, 得到 {out!r}")
    except TooComplexError:
        pass
    except CalcError as e:
        raise AssertionError(f"[{label}] 期望复杂错误, 却得到格式错误: {e!r}") from e
    except Exception as e:
        raise AssertionError(f"[{label}] 异常类型错误: {e!r}") from e


def run():
    # ---- 普通计算 ----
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
    # 函数名无括号缩写(数学习惯):sinx = sin(x), 不能被隐式乘法拆成 s*i*n*x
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
    # 用户报告用例:sinx/tanz 不应引入 i*n*s / a*n*t*z
    out = expect_ok("二重积分缩写", "∫∫(x+sinx+y**2+tanz, x, 0, pi/2, y, 1, 2)", "tan(z)")
    assert "i*n*s" not in out and "a*n*t" not in out, f"出现隐式乘法拆分: {out}"
    expect_ok("隐式乘法", "2x+1", "2*x + 1")
    expect_ok("中括号", "[x+1]*[x-1]", "x**2 - 1")
    expect_ok("大括号", "{x+1}*{x-1}", "x**2 - 1")
    expect_ok("根号", "√(4)", "2")
    expect_ok("上标", "x²+x³", "x**2*(x + 1)")
    expect_ok("希腊变量", "theta+alpha", "alpha + theta")
    expect_ok("化简", "x**2+2*x+1", "x**2 + 2*x + 1")

    # ---- 不定积分 ----
    expect_ok("不定积分", "∫(x**2, x)", "x**3/3")
    expect_ok("不定积分sin", "∫(sin(x), x)", "-cos(x)")
    expect_ok("不定积分e", "∫(exp(x), x)", "exp(x)")

    # ---- 定积分 ----
    expect_ok("定积分", "∫(x**2, x, 0, 1)", "1/3")
    expect_ok("定积分负", "∫(sin(x), x, 0, pi)", "2")
    expect_ok("定积分e^-x²", "∫(exp(-x**2), x, 0, 1)", "0.746824132812")

    # ---- 二重积分 ----
    expect_ok("二重", "∫∫(x*y, x, 0, 1, y, 0, 1)", "1/4")
    expect_ok("二重函数界", "∫∫(x*y, x, 0, y, y, 0, 1)", "1/8")
    expect_ok("二重复杂", "∫∫(exp(-x**2-y**2), x, -1, 1, y, -1, 1)", "2.23098514140")

    # ---- 三重积分 ----
    expect_ok("三重", "∫∫∫(x*y*z, x, 0, 1, y, 0, 1, z, 0, 1)", "1/8")
    expect_ok("三重函数界", "∫∫∫(x*y*z, x, 0, y, y, 0, z, z, 0, 1)", "1/48")

    # ---- 求导 ----
    expect_ok("一阶导", "d(x**3, x)", "3*x**2")
    expect_ok("二阶导", "d(x**4, x, 2)", "12*x**2")
    expect_ok("三阶导sin", "d(sin(x), x, 3)", "-cos(x)")
    expect_ok("多元导", "d(x*y**2, y)", "2*x*y")

    # ---- 错误处理 ----
    expect_err("空输入", "", "表达式为空")
    expect_err("括号不全", "∫(x**2, x, 0, 1", "括号不全")
    expect_err("多余括号", "x+1)", "括号不全")
    expect_err("缺被积函数", "∫(, x)", "缺少被积函数")
    expect_err("定积分缺上下限", "∫(x**2, x, 0)", "定积分格式不正确")
    expect_err("二重缺参数", "∫∫(x*y, x, 0, 1)", "二重积分")
    expect_err("未填占位符", "∫(x**2, 〔下限〕, 〔上限〕)", "缺少下限")
    # 积分/求导可与普通运算组合(新能力)
    expect_ok("积分组合", "∫(x, x)+1", "x**2/2 + 1")
    expect_ok("exp(定积分)", "exp(∫(x, x, 0, 1))", "exp(1/2)")
    expect_err("绝对值不配对", "|x", "不配对")
    # ---- 输入安全(parse_expr 底层是 eval,白名单必须拦截) ----
    expect_err("恶意_下划线", "__import__('os')", "不支持的字符")
    expect_err("恶意属性", "x.__class__", "不支持的字符")
    expect_err("等号", "x=2", "不支持的字符")
    expect_err("冒号", "x:2", "不支持的字符")
    expect_err("求导格式", "d(x**2)", "求导格式不正确")
    expect_err("求导阶数", "d(x**2, x, 0)", "正整数")
    expect_err("求导非整数", "d(x**2, x, 2.5)", "整数")
    expect_err("求导非数字", "d(x**2, x, 阶数)", "不支持的字符")
    expect_err("多个积分", "∫(x, x)+∫(x, x)", "一次只能计算")

    # ---- 过于复杂 ----
    expect_ok("Fresnel可求", "∫(sin(x**2), x, 0, 1)", "0.31026830")
    expect_ok("e^-x²不定(erf)", "∫(exp(-x**2), x)", "erf(x)")
    expect_ok("Si函数", "∫(sin(x)/x, x)", "Si(x)")
    expect_complex("x^x不定", "∫(x**x, x)")

    print("ALL ENGINE TESTS PASSED")


if __name__ == "__main__":
    run()
