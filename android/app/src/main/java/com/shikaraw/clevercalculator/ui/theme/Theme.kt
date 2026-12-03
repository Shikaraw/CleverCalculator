package com.shikaraw.clevercalculator.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

private val LightColors = lightColorScheme(
    primary = Color(0xFF4F46E5),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE5E7FF),
    onPrimaryContainer = Color(0xFF171B4A),
    secondary = Color(0xFF0F766E),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD5F5F0),
    onSecondaryContainer = Color(0xFF043B36),
    background = Color(0xFFF7F8FC),
    onBackground = Color(0xFF171A24),
    surface = Color.White,
    onSurface = Color(0xFF171A24),
    surfaceVariant = Color(0xFFEDEFF7),
    onSurfaceVariant = Color(0xFF555D75),
    outline = Color(0xFFC7CBD9)
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFFA5B4FC),
    onPrimary = Color(0xFF11142A),
    primaryContainer = Color(0xFF303A78),
    onPrimaryContainer = Color(0xFFE0E5FF),
    secondary = Color(0xFF5EEAD4),
    onSecondary = Color(0xFF052E2B),
    secondaryContainer = Color(0xFF134E4A),
    onSecondaryContainer = Color(0xFFCCFBF1),
    background = Color(0xFF0E111A),
    onBackground = Color(0xFFE5E8F2),
    surface = Color(0xFF161B28),
    onSurface = Color(0xFFE5E8F2),
    surfaceVariant = Color(0xFF232A3A),
    onSurfaceVariant = Color(0xFFB7C0D6),
    outline = Color(0xFF3A435B)
)

@Composable
fun CleverCalcTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = MaterialTheme.typography,
        content = content
    )
}
