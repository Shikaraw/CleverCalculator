package com.shikaraw.clevercalculator.model

enum class CalcMode(
    val key: String,
    val label: String,
    val glyph: String,
    val hint: String,
    val example: String,
    val conditionsHint: String = ""
) {
    CALCULUS(
        "calculus", "微积分", "∫",
        "输入积分、求导或普通表达式",
        "∫(x**2, x, 0, 1)"
    ),
    MATRIX(
        "matrix", "矩阵", "▦",
        "输入矩阵字面量或 det / inverse / rref 等操作",
        "inverse([[1, 2], [3, 4]])"
    ),
    ODE(
        "ode", "微分方程", "y′",
        "输入 y' / y'' / dy/dx 方程",
        "y''+3*y'+2*y=0",
        "可选初值条件,每行一条,例如 y|x=0=1"
    );

    companion object {
        fun fromKey(key: String?): CalcMode =
            entries.firstOrNull { it.key == key } ?: CALCULUS
    }
}
