package com.shikaraw.clevercalculator.data

import android.content.Context

data class WidgetSnapshot(
    val modeLabel: String,
    val expression: String,
    val result: String
)

object WidgetStateStore {
    private const val PREFS = "clevercalc_widget"
    private const val MODE = "mode"
    private const val EXPR = "expr"
    private const val RESULT = "result"

    fun save(context: Context, modeLabel: String, expression: String, result: String) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit()
            .putString(MODE, modeLabel)
            .putString(EXPR, expression.trim().take(120))
            .putString(RESULT, result.lineSequence().firstOrNull()?.take(160).orEmpty())
            .apply()
    }

    fun read(context: Context): WidgetSnapshot? {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val result = prefs.getString(RESULT, null) ?: return null
        return WidgetSnapshot(
            modeLabel = prefs.getString(MODE, "微积分") ?: "微积分",
            expression = prefs.getString(EXPR, "") ?: "",
            result = result
        )
    }
}
