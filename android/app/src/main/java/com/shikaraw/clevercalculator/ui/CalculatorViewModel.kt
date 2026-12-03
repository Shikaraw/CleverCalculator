package com.shikaraw.clevercalculator.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.shikaraw.clevercalculator.data.HistoryEntry
import com.shikaraw.clevercalculator.data.HistoryStore
import com.shikaraw.clevercalculator.data.PythonBridge
import com.shikaraw.clevercalculator.data.WidgetStateStore
import com.shikaraw.clevercalculator.model.CalcMode
import com.shikaraw.clevercalculator.model.CalcResult
import com.shikaraw.clevercalculator.widget.CalculatorWidgetProvider
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

data class UiState(
    val mode: CalcMode = CalcMode.CALCULUS,
    val input: String = CalcMode.CALCULUS.example,
    val conditions: String = "",
    val loading: Boolean = false,
    val result: CalcResult? = null,
    val error: String? = null,
    val history: List<HistoryEntry> = emptyList()
)

class CalculatorViewModel(application: Application) : AndroidViewModel(application) {
    private val appContext = application.applicationContext
    private val _state = MutableStateFlow(
        UiState(history = HistoryStore.load(appContext))
    )
    val state: StateFlow<UiState> = _state.asStateFlow()

    fun setMode(mode: CalcMode) {
        if (mode == _state.value.mode) return
        _state.update {
            it.copy(
                mode = mode,
                input = if (it.input.isBlank()) mode.example else it.input,
                result = null,
                error = null
            )
        }
    }

    fun setModeFromKey(key: String?) {
        if (key.isNullOrBlank()) return
        setMode(CalcMode.fromKey(key))
    }

    fun openModeFromWidget(key: String) {
        val mode = CalcMode.fromKey(key)
        _state.update {
            it.copy(
                mode = mode,
                input = mode.example,
                conditions = "",
                result = null,
                error = null
            )
        }
    }

    fun setInput(value: String) {
        _state.update { it.copy(input = value, error = null) }
    }

    fun appendToken(token: String) {
        _state.update { current ->
            current.copy(input = current.input + token, error = null)
        }
    }

    fun setConditions(value: String) {
        _state.update { it.copy(conditions = value, error = null) }
    }

    fun useExample() {
        _state.update { it.copy(input = it.mode.example, result = null, error = null) }
    }

    fun clear() {
        _state.update {
            it.copy(input = "", conditions = "", result = null, error = null)
        }
    }

    fun calculate() {
        val snapshot = _state.value
        if (snapshot.loading || snapshot.input.isBlank()) return
        _state.update { it.copy(loading = true, error = null) }
        viewModelScope.launch {
            val outcome = try {
                withContext(Dispatchers.IO) {
                    PythonBridge.calculate(
                        appContext,
                        snapshot.mode,
                        snapshot.input,
                        if (snapshot.mode == CalcMode.ODE) snapshot.conditions else ""
                    )
                }
            } catch (exc: CancellationException) {
                throw exc
            } catch (exc: Throwable) {
                _state.update {
                    it.copy(
                        loading = false,
                        result = null,
                        error = "计算引擎启动失败:${exc.message ?: exc.javaClass.simpleName}"
                    )
                }
                return@launch
            }

            if (!outcome.ok) {
                _state.update {
                    it.copy(loading = false, result = null,
                        error = outcome.error ?: "计算失败")
                }
                return@launch
            }

            val now = System.currentTimeMillis()
            val entry = HistoryEntry(
                id = now,
                mode = snapshot.mode.key,
                modeLabel = snapshot.mode.label,
                input = snapshot.input,
                result = outcome.text,
                time = now
            )
            val history = withContext(Dispatchers.IO) {
                HistoryStore.add(appContext, entry)
            }
            WidgetStateStore.save(
                appContext,
                snapshot.mode.label,
                snapshot.input,
                outcome.text
            )
            _state.update {
                it.copy(
                    loading = false,
                    result = outcome,
                    error = null,
                    history = history
                )
            }
            CalculatorWidgetProvider.updateAll(appContext)
        }
    }

    fun loadHistory(entry: HistoryEntry) {
        _state.update {
            it.copy(
                mode = CalcMode.fromKey(entry.mode),
                input = entry.input,
                result = CalcResult(
                    ok = true,
                    text = entry.result,
                    math = "",
                    latex = "",
                    headline = "历史结果",
                    error = null,
                    kind = null
                ),
                error = null
            )
        }
    }

    fun clearHistory() {
        HistoryStore.clear(appContext)
        _state.update { it.copy(history = emptyList()) }
    }
}
