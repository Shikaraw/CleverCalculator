package com.shikaraw.clevercalculator.ui

import android.graphics.Color as AndroidColor
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.viewinterop.AndroidView
import org.json.JSONObject

@Composable
fun LatexView(
    latex: String,
    color: Color,
    modifier: Modifier = Modifier
) {
    if (latex.isBlank()) return
    val latestLatex by rememberUpdatedState(latex)
    val latestColor by rememberUpdatedState(color)
    var ready by remember { mutableStateOf(false) }

    AndroidView(
        modifier = modifier,
        factory = { context ->
            WebView(context).apply {
                setBackgroundColor(AndroidColor.TRANSPARENT)
                isVerticalScrollBarEnabled = false
                isHorizontalScrollBarEnabled = false
                settings.javaScriptEnabled = true
                settings.domStorageEnabled = true
                settings.allowFileAccess = true
                settings.allowFileAccessFromFileURLs = true
                settings.allowContentAccess = true
                settings.loadsImagesAutomatically = true
                webViewClient = object : WebViewClient() {
                    override fun onPageFinished(view: WebView, url: String?) {
                        ready = true
                        render(view, latestLatex, latestColor)
                    }
                }
                loadUrl("file:///android_asset/katex/view.html")
            }
        },
        update = { view ->
            if (ready) render(view, latestLatex, latestColor)
        }
    )
}

private fun render(view: WebView, latex: String, color: Color) {
    if (latex.isBlank()) return
    val hex = String.format("#%06X", 0xFFFFFF and color.toArgb())
    val js = "renderMath(${JSONObject.quote(latex)}, ${JSONObject.quote(hex)})"
    view.evaluateJavascript(js, null)
}
