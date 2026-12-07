package com.auraplayer.android

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

@Composable
fun AuraTheme(content: @Composable () -> Unit) {
    val colors = darkColorScheme(
        primary = Color(0xFF6FB6FF),
        onPrimary = Color(0xFF04122B),
        secondary = Color(0xFFFF6B6B),
        onSecondary = Color.White,
        background = Color(0xFF070B14),
        onBackground = Color(0xFFF4F7FF),
        surface = Color(0xFF111A2C),
        onSurface = Color(0xFFF4F7FF),
        surfaceVariant = Color(0xFF1B2740),
        onSurfaceVariant = Color(0xFFAAB9D6),
    )
    val typography = Typography(
        headlineMedium = TextStyle(
            fontFamily = FontFamily.SansSerif,
            fontWeight = FontWeight.Bold,
            fontSize = 26.sp,
        ),
        titleLarge = TextStyle(
            fontFamily = FontFamily.SansSerif,
            fontWeight = FontWeight.Bold,
            fontSize = 20.sp,
        ),
        bodyMedium = TextStyle(
            fontFamily = FontFamily.SansSerif,
            fontSize = 14.sp,
        ),
    )
    MaterialTheme(colorScheme = colors, typography = typography, content = content)
}
