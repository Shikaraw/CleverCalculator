"""计算引擎共用异常类型。

两个异常分工明确:
- CalcError      : 输入格式问题(括号、占位符、参数个数、下标越界…),提示"表达式格式不正确: …"
- TooComplexError: 输入合法但无法求出解析解(如 ∫x^x dx),提示"表达式过于复杂, 无法求出!"
"""

from __future__ import annotations


class CalcError(Exception):
    """格式错误:界面提示"表达式格式不正确: ..."。"""


class TooComplexError(Exception):
    """无法求出:界面提示"表达式过于复杂, 无法求出!"。"""
