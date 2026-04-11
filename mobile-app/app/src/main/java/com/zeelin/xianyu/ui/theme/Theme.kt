package com.zeelin.xianyu.ui.theme

import android.app.Activity
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat

val ShellBackground = Color(0xFFF1F4F8)
val ShellSurface = Color(0xFFFFFFFF)
val ShellSurfaceMuted = Color(0xFFE7EDF3)
val BrandBlue = Color(0xFF1F5D8D)
val BrandGreen = Color(0xFF2D8A70)
val BrandPurple = Color(0xFF695F9C)
val BrandAmber = Color(0xFFD28B2D)
val BrandRed = Color(0xFFC04A3A)
val TextStrong = Color(0xFF12263A)
val TextMuted = Color(0xFF65778A)
val BorderSubtle = Color(0xFFD7E0EA)
val SidebarNavy = Color(0xFF132436)

private val LightColors = lightColorScheme(
    primary = BrandBlue,
    secondary = BrandGreen,
    tertiary = BrandPurple,
    background = ShellBackground,
    surface = ShellSurface,
    surfaceVariant = ShellSurfaceMuted,
    onPrimary = Color.White,
    onSecondary = Color.White,
    onBackground = TextStrong,
    onSurface = TextStrong,
    onSurfaceVariant = TextMuted,
    error = BrandRed,
)

private val DarkColors = darkColorScheme(
    primary = BrandBlue,
    secondary = BrandGreen,
    tertiary = BrandPurple,
    background = SidebarNavy,
    surface = Color(0xFF16293D),
    onPrimary = Color.White,
    onBackground = Color(0xFFF4F7FA),
    onSurface = Color(0xFFF4F7FA),
    onSurfaceVariant = Color(0xFFB7C5D4),
    error = Color(0xFFFF8070),
)

@Composable
fun XianyuTheme(
    darkTheme: Boolean = false,
    content: @Composable () -> Unit,
) {
    val colorScheme = if (darkTheme) DarkColors else LightColors
    val view = LocalView.current
    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as Activity).window
            window.statusBarColor = colorScheme.background.toArgb()
            WindowCompat.getInsetsController(window, view).isAppearanceLightStatusBars = !darkTheme
        }
    }

    MaterialTheme(
        colorScheme = colorScheme,
        typography = Typography,
        content = content,
    )
}
