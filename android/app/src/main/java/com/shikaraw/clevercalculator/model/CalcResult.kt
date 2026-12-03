package com.shikaraw.clevercalculator.model

import org.json.JSONObject

data class CalcResult(
    val ok: Boolean,
    val text: String,
    val math: String,
    val latex: String,
    val headline: String,
    val error: String?,
    val kind: String?
) {
    companion object {
        fun fromJson(raw: String): CalcResult {
            val json = JSONObject(raw)
            return CalcResult(
                ok = json.optBoolean("ok", false),
                text = json.optString("text", ""),
                math = json.optString("math", ""),
                latex = json.optString("latex", ""),
                headline = json.optString("headline", "结果"),
                error = json.optString("error", "").ifBlank { null },
                kind = json.optString("kind", "").ifBlank { null }
            )
        }
    }
}
