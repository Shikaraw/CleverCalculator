"""把引擎的展示文本转换成 KaTeX 可渲染的 LaTeX。

只处理结果卡里常见的标量、方程、矩阵;遇到中文说明时返回空字符串,
由 Compose 端退化为纯文本显示。
"""

from __future__ import annotations

import re

from sympy import Matrix, latex
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

_TRANSFORMS = standard_transformations + (
    convert_xor,
    implicit_multiplication_application,
)
_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")
_REL_RE = re.compile(r"\s*(=|≅|≃|≈|≤|≥|→)\s*")
_REL_TEX = {"≅": r"\cong", "≃": r"\simeq", "≈": r"\approx",
            "≤": r"\leq", "≥": r"\geq", "→": r"\to"}
_SUBSCRIPT = {chr(0x2080 + i): "_" + str(i) for i in range(10)}


def _clean(text: str) -> str:
    text = text.strip()
    for old, new in _SUBSCRIPT.items():
        text = text.replace(old, new)
    # 引擎也可能把积分常数写成 C1/C2,统一成 SymPy 可识别的 C_1/C_2。
    text = re.sub(r"\bC([0-9]+)\b", r"C_\1", text)
    text = (text.replace("π", "pi").replace("∞", "oo")
            .replace("·", "*").replace("×", "*").replace("÷", "/"))
    return text


def _parse(expr: str):
    return parse_expr(_clean(expr), transformations=_TRANSFORMS,
                      evaluate=True)


def _latex_expr(expr: str) -> str:
    obj = _parse(expr)
    if isinstance(obj, (list, tuple)):
        rows = []
        for row in obj:
            if not isinstance(row, (list, tuple)):
                raise ValueError("不是矩阵")
            rows.append(list(row))
        if not rows or any(len(row) != len(rows[0]) for row in rows):
            raise ValueError("矩阵行长度不一致")
        obj = Matrix(rows)
    return latex(obj)


def to_latex(text: str) -> str:
    """返回 KaTeX 字符串;无法安全转换时返回空字符串。"""
    raw = (text or "").strip()
    if not raw or _CJK_RE.search(raw):
        return ""
    try:
        # 矩阵字面量
        if raw.startswith("[[") and raw.endswith("]]"):
            return _latex_expr(raw)
        match = _REL_RE.search(raw)
        if match and match.start() > 0 and match.end() < len(raw):
            left = raw[:match.start()].strip()
            right = raw[match.end():].strip()
            rel = match.group(1)
            rel_tex = "=" if rel == "=" else _REL_TEX.get(rel, rel)
            return f"{_latex_expr(left)} {rel_tex} {_latex_expr(right)}"
        return _latex_expr(raw)
    except Exception:  # noqa: BLE001
        return ""
