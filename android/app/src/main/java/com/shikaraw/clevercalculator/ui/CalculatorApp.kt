package com.shikaraw.clevercalculator.ui

import android.widget.Toast
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.shikaraw.clevercalculator.data.HistoryEntry
import com.shikaraw.clevercalculator.model.CalcMode
import com.shikaraw.clevercalculator.model.CalcResult

private val ModeAccents = mapOf(
    CalcMode.CALCULUS to Color(0xFF4F46E5),
    CalcMode.MATRIX to Color(0xFF0F766E),
    CalcMode.ODE to Color(0xFFB45309)
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CalculatorApp(viewModel: CalculatorViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(
                            "CleverCalculator",
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 20.sp
                        )
                        Text(
                            "微积分 · 矩阵 · 微分方程",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background
                )
            )
        },
        bottomBar = {
            NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                CalcMode.entries.forEach { mode ->
                    NavigationBarItem(
                        selected = state.mode == mode,
                        onClick = { viewModel.setMode(mode) },
                        icon = { Text(mode.glyph, fontSize = 20.sp) },
                        label = { Text(mode.label, fontSize = 12.sp) }
                    )
                }
            }
        }
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .imePadding()
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item { Spacer(Modifier.height(2.dp)) }
            item { ModeBanner(state.mode) }
            item {
                ExpressionCard(
                    mode = state.mode,
                    input = state.input,
                    onInput = viewModel::setInput,
                    conditions = state.conditions,
                    onConditions = viewModel::setConditions
                )
            }
            item {
                ActionRow(
                    loading = state.loading,
                    canCalculate = state.input.isNotBlank(),
                    onCalculate = viewModel::calculate,
                    onClear = viewModel::clear
                )
            }
            state.result?.let { result ->
                item { ResultCard(result) }
            }
            state.error?.let { error ->
                item { ErrorCard(error) }
            }
            item { QuickKeypad(onToken = viewModel::appendToken) }
            item {
                ExampleChips(
                    mode = state.mode,
                    onPick = viewModel::setInput
                )
            }
            if (state.history.isNotEmpty()) {
                item {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Text(
                            "最近结果",
                            fontWeight = FontWeight.SemiBold,
                            modifier = Modifier.weight(1f)
                        )
                        TextButton(onClick = viewModel::clearHistory) {
                            Text("清空")
                        }
                    }
                }
                items(state.history.take(6), key = { it.id }) { entry ->
                    HistoryCard(entry, onClick = { viewModel.loadHistory(entry) })
                }
            }
            item {
                Text(
                    "提示:长按桌面 → 小部件 → CleverCalculator,可添加计算结果组件。",
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 4.dp, bottom = 24.dp)
                )
            }
        }
    }
}

@Composable
private fun ModeBanner(mode: CalcMode) {
    val accent = ModeAccents[mode] ?: MaterialTheme.colorScheme.primary
    Surface(
        color = accent.copy(alpha = 0.10f),
        shape = RoundedCornerShape(16.dp),
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                mode.glyph,
                fontSize = 22.sp,
                color = accent,
                modifier = Modifier.width(32.dp)
            )
            Column(Modifier.weight(1f)) {
                Text(mode.label, fontWeight = FontWeight.SemiBold)
                Text(
                    mode.hint,
                    fontSize = 11.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
    }
}

@Composable
private fun ExpressionCard(
    mode: CalcMode,
    input: String,
    onInput: (String) -> Unit,
    conditions: String,
    onConditions: (String) -> Unit
) {
    Card(
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        ),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp)
    ) {
        Column(Modifier.padding(14.dp)) {
            OutlinedTextField(
                value = input,
                onValueChange = onInput,
                modifier = Modifier.fillMaxWidth(),
                label = { Text("${mode.label}表达式") },
                placeholder = { Text(mode.example, fontSize = 13.sp) },
                minLines = 3,
                maxLines = 6,
                shape = RoundedCornerShape(14.dp),
                textStyle = MaterialTheme.typography.bodyLarge.copy(
                    fontFamily = FontFamily.Monospace
                )
            )
            if (mode == CalcMode.ODE) {
                Spacer(Modifier.height(8.dp))
                OutlinedTextField(
                    value = conditions,
                    onValueChange = onConditions,
                    modifier = Modifier.fillMaxWidth(),
                    label = { Text("初值条件(可选)") },
                    placeholder = { Text(mode.conditionsHint, fontSize = 12.sp) },
                    minLines = 1,
                    maxLines = 3,
                    shape = RoundedCornerShape(14.dp),
                    textStyle = MaterialTheme.typography.bodyMedium.copy(
                        fontFamily = FontFamily.Monospace
                    )
                )
            }
        }
    }
}

@Composable
private fun ActionRow(
    loading: Boolean,
    canCalculate: Boolean,
    onCalculate: () -> Unit,
    onClear: () -> Unit
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        Button(
            onClick = onCalculate,
            enabled = canCalculate && !loading,
            modifier = Modifier
                .weight(1f)
                .height(50.dp),
            shape = RoundedCornerShape(14.dp)
        ) {
            if (loading) {
                CircularProgressIndicator(
                    modifier = Modifier.size(18.dp),
                    strokeWidth = 2.dp,
                    color = MaterialTheme.colorScheme.onPrimary
                )
                Spacer(Modifier.width(8.dp))
                Text("计算中…")
            } else {
                Text("计算", fontWeight = FontWeight.SemiBold)
            }
        }
        OutlinedButton(
            onClick = onClear,
            modifier = Modifier.height(50.dp),
            shape = RoundedCornerShape(14.dp)
        ) {
            Text("清空")
        }
    }
}

@Composable
private fun ResultCard(result: CalcResult) {
    val clipboard = LocalClipboardManager.current
    val context = LocalContext.current
    Card(
        shape = RoundedCornerShape(20.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.primaryContainer
        )
    ) {
        Column(Modifier.padding(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    result.headline,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier.weight(1f)
                )
                TextButton(onClick = {
                    clipboard.setText(AnnotatedString(result.text))
                    Toast.makeText(context, "已复制结果", Toast.LENGTH_SHORT).show()
                }) {
                    Text("复制")
                }
            }
            SelectionContainer {
                Text(
                    result.text,
                    fontSize = 13.sp,
                    fontFamily = FontFamily.Monospace,
                    color = MaterialTheme.colorScheme.onPrimaryContainer
                )
            }
            if (result.latex.isNotBlank()) {
                Spacer(Modifier.height(10.dp))
                Surface(
                    color = MaterialTheme.colorScheme.surface,
                    shape = RoundedCornerShape(14.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    LatexView(
                        latex = result.latex,
                        color = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(112.dp)
                            .padding(horizontal = 8.dp, vertical = 4.dp)
                    )
                }
            } else if (result.math.isNotBlank()) {
                Spacer(Modifier.height(8.dp))
                Text(
                    result.math,
                    fontFamily = FontFamily.Monospace,
                    fontSize = 16.sp,
                    color = MaterialTheme.colorScheme.onPrimaryContainer
                )
            }
        }
    }
}

@Composable
private fun ErrorCard(message: String) {
    Card(
        shape = RoundedCornerShape(18.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.errorContainer
        )
    ) {
        Column(Modifier.padding(14.dp)) {
            Text(
                "无法计算",
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onErrorContainer
            )
            Text(
                message,
                fontSize = 13.sp,
                color = MaterialTheme.colorScheme.onErrorContainer,
                modifier = Modifier.padding(top = 4.dp)
            )
        }
    }
}

private data class KeyToken(val label: String, val insert: String = label)

private val QuickTokens = listOf(
    KeyToken("π"), KeyToken("∫(", "∫("), KeyToken("√(", "sqrt("),
    KeyToken("^"), KeyToken("("), KeyToken(")"), KeyToken("["),
    KeyToken("]"), KeyToken("+"), KeyToken("−", "-"), KeyToken("*"),
    KeyToken("/"), KeyToken("="), KeyToken(","), KeyToken("x"),
    KeyToken("y"), KeyToken("sin(", "sin("), KeyToken("cos(", "cos("),
    KeyToken("ln(", "ln("), KeyToken("e")
)

@Composable
private fun QuickKeypad(onToken: (String) -> Unit) {
    Column {
        Text(
            "快捷输入",
            fontSize = 12.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(bottom = 6.dp)
        )
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(7.dp)
        ) {
            QuickTokens.forEach { token ->
                FilledTonalButton(
                    onClick = { onToken(token.insert) },
                    shape = RoundedCornerShape(10.dp),
                    contentPadding = androidx.compose.foundation.layout.PaddingValues(
                        horizontal = 11.dp,
                        vertical = 6.dp
                    )
                ) {
                    Text(token.label, fontSize = 13.sp, fontFamily = FontFamily.Monospace)
                }
            }
        }
    }
}

@Composable
private fun ExampleChips(mode: CalcMode, onPick: (String) -> Unit) {
    val examples = when (mode) {
        CalcMode.CALCULUS -> listOf(
            "∫(x**2, x, 0, 1)",
            "d(x**4, x, 2)",
            "solve(x**2 - 4, x)"
        )
        CalcMode.MATRIX -> listOf(
            "[[1, 2], [3, 4]]",
            "det([[1, 2], [3, 4]])",
            "inverse([[1, 2], [3, 4]])"
        )
        CalcMode.ODE -> listOf(
            "y'=y/x",
            "y''+3*y'+2*y=0",
            "y'=2*x*y"
        )
    }
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(7.dp)
    ) {
        examples.forEach { example ->
            AssistChip(
                onClick = { onPick(example) },
                label = {
                    Text(
                        example,
                        fontSize = 11.sp,
                        fontFamily = FontFamily.Monospace,
                        maxLines = 1
                    )
                }
            )
        }
    }
}

@Composable
private fun HistoryCard(entry: HistoryEntry, onClick: () -> Unit) {
    Card(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(14.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.6f)
        )
    ) {
        Column(Modifier.padding(12.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    entry.modeLabel,
                    fontSize = 11.sp,
                    color = ModeAccents[CalcMode.fromKey(entry.mode)]
                        ?: MaterialTheme.colorScheme.primary,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f)
                )
                Text(
                    "点击回填",
                    fontSize = 10.sp,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            Text(
                entry.input,
                fontFamily = FontFamily.Monospace,
                fontSize = 13.sp,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.padding(top = 3.dp)
            )
            Text(
                entry.result,
                fontSize = 12.sp,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 2.dp)
            )
        }
    }
}
