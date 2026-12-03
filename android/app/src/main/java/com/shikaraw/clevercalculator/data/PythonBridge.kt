package com.shikaraw.clevercalculator.data

import android.content.Context
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import com.shikaraw.clevercalculator.model.CalcMode
import com.shikaraw.clevercalculator.model.CalcResult
import org.json.JSONArray

object PythonBridge {
    @Synchronized
    private fun ensureStarted(context: Context) {
        if (!Python.isStarted()) {
            Python.start(AndroidPlatform(context.applicationContext))
        }
    }

    @Synchronized
    fun calculate(
        context: Context,
        mode: CalcMode,
        expression: String,
        conditions: String
    ): CalcResult {
        ensureStarted(context)
        val conditionArray = JSONArray()
        conditions.lineSequence()
            .map { it.trim() }
            .filter { it.isNotEmpty() }
            .forEach { conditionArray.put(it) }
        val raw = Python.getInstance()
            .getModule("engine_api")
            .callAttr("calculate", mode.key, expression, conditionArray.toString())
            .toString()
        return CalcResult.fromJson(raw)
    }
}
