"""三个计算引擎共用的文本工具。

集中放置括号匹配、顶层逗号拆分、占位符检查等纯函数,
避免微积分 / 矩阵 / 微分方程引擎各写一份实现而出现行为差异。
"""

from __future__ import annotations

import re

from .errors import CalcError

# 〔名字〕:模板中可点击填写的高亮占位符
PLACEHOLDER_RE = re.compile(r"〔[^〕]*〕")

# unicode 下标 -> ASCII(C₁ 与 C_1 等价,便于渲染与解析)
UNICODE_SUBSCR = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")

# 上标数字 -> **n(输入 x² 时使用)
SUPERSCRIPT_POW = {"²": "**2", "³": "**3", "⁴": "**4", "⁵": "**5"}


def match_paren(s: str, start: int) -> int:
    """从 s[start] == '(' 开始,返回与之配对的 ')' 下标。"""
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "(":
            depth += 1
        elif s[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    raise CalcError("括号不全")


def split_top(s: str) -> list[str]:
    """按最外层逗号拆分(不进入括号内部)。"""
    parts: list[str] = []
    depth = 0
    cur = ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    parts.append(cur.strip())
    return parts


def check_brackets(s: str) -> None:
    """检查圆括号配平(引擎清洗后只剩圆括号)。"""
    depth = 0
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise CalcError("括号不全, 请检查是否有多余的右括号")
    if depth > 0:
        raise CalcError("括号不全, 缺少右括号")


def find_placeholders(text: str) -> list[tuple[int, int, str]]:
    """返回所有占位符位置 [(起始, 结束, 内容), ...],供界面点击定位。"""
    return [(m.start(), m.end(), m.group(0)) for m in PLACEHOLDER_RE.finditer(text)]


def check_placeholders(s: str) -> None:
    """输入仍含 〔…〕 占位符时,给出"缺少 xx"的准确提示。"""
    if "〔" in s or "〕" in s:
        missing = [m.group(0).strip("〔〕") for m in PLACEHOLDER_RE.finditer(s)]
        if missing:
            more = "" if len(missing) <= 3 else " 等"
            raise CalcError("缺少" + "、".join(missing[:3]) + more)
        raise CalcError("输入含有未填写的占位符")
