package com.shikaraw.clevercalculator.data

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

data class HistoryEntry(
    val id: Long,
    val mode: String,
    val modeLabel: String,
    val input: String,
    val result: String,
    val time: Long
)

object HistoryStore {
    private const val PREFS = "clevercalc_history"
    private const val KEY = "entries"
    private const val MAX = 30

    fun load(context: Context): List<HistoryEntry> {
        val raw = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getString(KEY, null) ?: return emptyList()
        return try {
            val array = JSONArray(raw)
            buildList {
                for (i in 0 until array.length()) {
                    val item = array.optJSONObject(i) ?: continue
                    add(
                        HistoryEntry(
                            id = item.optLong("id"),
                            mode = item.optString("mode", "calculus"),
                            modeLabel = item.optString("modeLabel", "微积分"),
                            input = item.optString("input"),
                            result = item.optString("result"),
                            time = item.optLong("time")
                        )
                    )
                }
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    fun add(context: Context, entry: HistoryEntry): List<HistoryEntry> {
        val existing = load(context)
        val updated = (listOf(entry) + existing.filterNot {
            it.mode == entry.mode && it.input == entry.input
        }).take(MAX)
        save(context, updated)
        return updated
    }

    fun save(context: Context, entries: List<HistoryEntry>) {
        val array = JSONArray()
        entries.forEach { entry ->
            array.put(JSONObject().apply {
                put("id", entry.id)
                put("mode", entry.mode)
                put("modeLabel", entry.modeLabel)
                put("input", entry.input)
                put("result", entry.result)
                put("time", entry.time)
            })
        }
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(KEY, array.toString()).apply()
    }

    fun clear(context: Context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().remove(KEY).apply()
    }
}
