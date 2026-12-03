"""Chaquopy 与 Kotlin 之间的计算接口。

Kotlin 侧始终传/收 JSON 字符串,避免在 JNI 边界处理复杂对象。
"""

from __future__ import annotations

import json

from clevercalc.core.calculus_engine import compute as calculus_compute
from clevercalc.core.display import parse_calculus, parse_matrix, parse_ode
from clevercalc.core.errors import CalcError, TooComplexError
from clevercalc.core.matrix_engine import compute as matrix_compute
from clevercalc.core.ode_engine import compute as ode_compute
from latex_util import to_latex


def _error(message: str, kind: str = "format") -> str:
    return json.dumps(
        {"ok": False, "error": message, "kind": kind},
        ensure_ascii=False,
    )


def calculate(mode: str, expression: str, conditions_json: str = "[]") -> str:
    """mode: calculus / matrix / ode;返回 JSON 字符串。"""
    text = (expression or "").strip()
    if not text:
        return _error("请输入表达式", "empty")
    try:
        if mode == "matrix":
            result = matrix_compute(text)
            display = parse_matrix(result)
        elif mode == "ode":
            try:
                conditions = json.loads(conditions_json or "[]")
            except json.JSONDecodeError:
                conditions = []
            if not isinstance(conditions, list):
                conditions = []
            conditions = [str(item).strip() for item in conditions
                          if str(item).strip()]
            display = parse_ode(ode_compute(text, conditions or None))
        else:
            display = parse_calculus(calculus_compute(text))

        latex_text = to_latex(display.math)
        if not latex_text and display.math:
            latex_text = to_latex(display.text)
        return json.dumps({
            "ok": True,
            "text": display.text,
            "math": display.math,
            "latex": latex_text,
            "headline": display.headline or "结果",
            "mode": mode,
        }, ensure_ascii=False)
    except CalcError as exc:
        return _error(str(exc), "format")
    except TooComplexError as exc:
        return _error(str(exc), "too_complex")
    except Exception as exc:  # noqa: BLE001
        return _error(f"计算失败:{exc}", "internal")
