package com.shikaraw.clevercalculator

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.shikaraw.clevercalculator.ui.CalculatorApp
import com.shikaraw.clevercalculator.ui.CalculatorViewModel
import com.shikaraw.clevercalculator.ui.theme.CleverCalcTheme
import com.shikaraw.clevercalculator.widget.CalculatorWidgetProvider

class MainActivity : ComponentActivity() {
    private val viewModel: CalculatorViewModel by viewModels()
    private var request by mutableStateOf(ModeRequest(null, 0L))

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        request = ModeRequest(intent.getStringExtra(CalculatorWidgetProvider.EXTRA_MODE), 0L)
        setContent {
            CleverCalcTheme {
                LaunchedEffect(request) {
                    request.key?.let { viewModel.openModeFromWidget(it) }
                }
                CalculatorApp(viewModel)
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        request = ModeRequest(
            intent.getStringExtra(CalculatorWidgetProvider.EXTRA_MODE),
            System.nanoTime()
        )
    }

    private data class ModeRequest(val key: String?, val nonce: Long)
}
