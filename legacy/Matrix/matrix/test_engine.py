"""矩阵计算引擎单元测试。

运行: python matrix/test_engine.py
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from matrix.engine import CalcError, TooComplexError, compute  # noqa: E402

PASS = 0
FAIL = 0


def check(name: str, expr: str, expect: str | None = None, *,
          kind: str | None = None, is_matrix: bool | None = None,
          label: str | None = None, judge: str | None = None,
          error: type | None = None):
    """断言计算结果的某些属性。expect 匹配 text 子串。"""
    global PASS, FAIL
    try:
        res = compute(expr)
        err = None
    except (CalcError, TooComplexError) as exc:
        res = None
        err = exc
    ok = True
    detail = ""
    if error is not None:
        ok = err is not None and isinstance(err, error)
        detail = f"期望异常 {error.__name__}, 实际 {'无异常' if err is None else type(err).__name__}"
    else:
        if err is not None:
            ok = False
            detail = f"抛异常 {err}"
        else:
            if expect is not None and expect not in res.text:
                ok = False
                detail = f"文本 {res.text!r} 不包含 {expect!r}"
            if kind is not None and res.kind != kind:
                ok = False
                detail = f"kind={res.kind!r}, 期望 {kind!r}"
            if is_matrix is not None and res.is_matrix != is_matrix:
                ok = False
                detail = f"is_matrix={res.is_matrix}, 期望 {is_matrix}"
            if label is not None and res.label != label:
                ok = False
                detail = f"label={res.label!r}, 期望 {label!r}"
            if judge is not None and res.judge_result != judge:
                ok = False
                detail = f"judge={res.judge_result!r}, 期望 {judge!r}"
    if ok:
        PASS += 1
    else:
        FAIL += 1
        print(f"FAIL: {name} :: {expr!r} -> {detail}")


# ---------------------------------------------------------------- 基础运算

check("矩阵字面量", "[[1,2],[3,4]]", is_matrix=True)
check("矩阵加法", "[[1,2],[3,4]] + [[1,1],[1,1]]", "[[2, 3], [4, 5]]", is_matrix=True)
check("数乘", "2*[[1,2],[3,4]]", "[[2, 4], [6, 8]]", is_matrix=True)
check("矩阵乘法", "[[1,2],[3,4]] * [[1,0],[0,1]]", "[[1, 2], [3, 4]]", is_matrix=True)
check("矩阵幂", "[[1,2],[3,4]]^2", "[[7, 10], [15, 22]]", is_matrix=True)
check("非方阵", "[[1,2]]", is_matrix=True)
check("1x2 相加", "[[1,2]] + [[3,4]]", "[[4, 6]]", is_matrix=True)

# ---------------------------------------------------------------- 经典操作

check("行列式", "det([[1,2],[3,4]])", "结果 = -2")
check("|A| 行列式", "|[[1,2],[3,4]]|", "结果 = -2")
check("转置", "transpose([[1,2],[3,4]])", "[[1, 3], [2, 4]]", is_matrix=True)
check("逆矩阵", "inverse([[1,2],[3,4]])", "[[-2, 1], [3/2, -1/2]]", is_matrix=True)
check("伴随", "adjugate([[1,2],[3,4]])", "[[4, -2], [-3, 1]]", is_matrix=True)
check("秩", "rank([[1,2],[2,4]])", "结果 = 1")
check("迹", "trace([[1,2],[3,4]])", "结果 = 5")

# ---------------------------------------------------------------- 特征理论

check("对角化", "diag([[2,1],[1,2]])", "D = [[1, 0], [0, 3]]")
check("特征值", "eigenval([[2,1],[1,2]])", "特征值")
check("特征向量", "eigenvect([[2,1],[1,2]])", "特征向量")

# ---------------------------------------------------------------- 子式与化简

check("余子式", "minor([[1,2],[3,4]], 1, 2)", "结果 = 3")
check("代数余子式", "cofactor([[1,2],[3,4]], 1, 2)", "结果 = -3")
check("顺序主子式1", "leading_minor([[2,1],[1,2]], 1)", "结果 = 2")
check("顺序主子式2", "leading_minor([[2,1],[1,2]], 2)", "结果 = 3")
check("行阶梯形", "echelon([[1,2],[3,4]])", "[[1, 2], [0, -2]]", is_matrix=True)
check("行最简形", "rref([[1,2],[3,4]])", "[[1, 0], [0, 1]]", is_matrix=True)
check("二次型", "quadratic([[2,1],[1,2]])", "x1**2", )
check("标准形", "standard([[2,1],[1,2]])", "标准形")
check("规范形", "normal([[2,1],[1,2]])", "规范形")

# ---------------------------------------------------------------- 初等变换

check("交换行", "swap([[1,2],[3,4]], 1, 2)",
      kind="transform", label=r"r_1 \leftrightarrow r_2",
      is_matrix=True, expect="[[3, 4], [1, 2]]")
check("交换列", "swapc([[1,2],[3,4]], 1, 2)",
      kind="transform", label=r"c_1 \leftrightarrow c_2",
      is_matrix=True, expect="[[2, 1], [4, 3]]")
check("行乘k", "mulrow([[1,2],[3,4]], 2, 3)",
      kind="transform", label=r"r_2 \times 3", expect="[[1, 2], [9, 12]]")
check("列乘k", "mulcol([[1,2],[3,4]], 1, -1)",
      kind="transform", label=r"c_1 \times -1", expect="[[-1, 2], [-3, 4]]")
check("行加k倍", "addrow([[1,2],[3,4]], 2, 2, 1)",
      kind="transform", label=r"r_2 + 2 \, r_1", expect="[[1, 2], [5, 8]]")
check("列加k倍", "addcol([[1,2],[3,4]], 2, 1, 1)",
      kind="transform", label=r"c_2 + 1 \, c_1", expect="[[1, 3], [3, 7]]")
check("乘0报错", "mulrow([[1,2],[3,4]], 1, 0)", error=CalcError)
check("下标越界", "swap([[1,2],[3,4]], 1, 5)", error=CalcError)
# 非整数下标不应被静默截断
check("余子式小数行报错", "minor([[1,2],[3,4]], 1.5, 1)", error=CalcError)
check("余子式小数列报错", "cofactor([[1,2],[3,4]], 1, 2.5)", error=CalcError)
check("顺序主子式小数报错", "leading_minor([[1,2],[3,4]], 1.5)", error=CalcError)
check("swap 小数报错", "swap([[1,2],[3,4]], 1.5, 2)", error=CalcError)
check("swapc 小数报错", "swapc([[1,2],[3,4]], 1, 2.0)", error=CalcError)
check("addrow 小数报错", "addrow([[1,2],[3,4]], 2.5, 1, 1)", error=CalcError)

# ---------------------------------------------------------------- 判断类

check("可逆", "invertible([[1,2],[3,4]])", kind="judge", label="可逆?", judge="可逆")
check("不可逆", "invertible([[1,2],[2,4]])", kind="judge", judge="不可逆")
check("对称", "symmetric([[1,2],[2,1]])", kind="judge", judge="对称矩阵")
check("反对称", "symmetric([[0,1],[-1,0]])", kind="judge", judge="反对称矩阵")
check("不对称", "symmetric([[1,2],[3,4]])", kind="judge", judge="不对称矩阵")
check("正交", "orthogonal([[0,1],[1,0]])", kind="judge", judge="正交矩阵")
check("不正交", "orthogonal([[1,2],[3,4]])", kind="judge", judge="不正交")
check("正定", "posdef([[2,1],[1,2]])", kind="judge", judge="正定矩阵")
check("半正定", "posdef([[1,0],[0,0]])", kind="judge", judge="半正定矩阵")
check("不正定", "posdef([[-1,0],[0,-1]])", kind="judge", judge="不正定")
check("线性相关", "dependent([[1,2],[2,4]])", kind="judge", judge="线性相关")
check("线性无关", "dependent([[1,2],[3,4]])", kind="judge", judge="线性无关")
check("等价", "equivalent([[1,0],[0,0]], [[1,1],[0,0]])", kind="judge", judge="等价")
check("不等价", "equivalent([[1,0],[0,1]], [[1,1],[0,0]])", kind="judge", judge="不等价")
check("相似", "similar([[1,0],[0,1]], [[1,0],[0,1]])", kind="judge", judge="相似")
check("合同", "congruent([[1,0],[0,-1]], [[2,0],[0,-3]])", kind="judge", judge="合同")
check("≅ 等价", "[[1,0],[0,0]] ≅ [[1,1],[0,0]]", kind="judge", judge="等价")

# ---------------------------------------------------------------- 符号矩阵

check("符号加", "A + B", expect="A + B")
check("符号幂", "A**2", expect="A**2")
check("符号数乘", "2*A", expect="2*A")
check("符号转置", "transpose(A)", expect="A.T")
check("符号矩阵变换报错", "swap(A, 1, 2)", error=CalcError)
check("符号矩阵判断报错", "invertible(A)", error=CalcError)

# ---------------------------------------------------------------- 单位阵

check("单位阵", "eye(3)", is_matrix=True, expect="[[1, 0, 0], [0, 1, 0], [0, 0, 1]]")

# ---------------------------------------------------------------- 异常

check("空输入", "", error=CalcError)
check("占位符未填", "det(〔矩阵〕)", error=CalcError)
check("括号不全", "[[1,2],[3,4]] +", error=CalcError)
check("奇异求逆", "inverse([[1,2],[2,4]])", error=CalcError)

print(f"\n{'-' * 40}\n通过 {PASS} 项, 失败 {FAIL} 项")
sys.exit(1 if FAIL else 0)
