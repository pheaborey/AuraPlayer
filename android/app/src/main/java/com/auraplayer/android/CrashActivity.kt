package com.auraplayer.android

import android.content.Intent
import android.os.Bundle
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

class CrashActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val report = getSharedPreferences(CRASH_PREFS, MODE_PRIVATE)
            .getString(KEY_REPORT, null)
            ?: "No crash report was saved."
        val labels = if (getSharedPreferences("aura", MODE_PRIVATE)
                .getString("language", "en") == "km"
        ) {
            strings(Language.KM)
        } else {
            strings(Language.EN)
        }

        setContent {
            val clipboard = LocalClipboardManager.current
            AuraTheme {
                CrashScreen(
                    report = report,
                    labels = labels,
                    onCopy = {
                        clipboard.setText(AnnotatedString(report))
                        Toast.makeText(this@CrashActivity, labels.copied, Toast.LENGTH_SHORT).show()
                    },
                    onShare = {
                        val share = Intent(Intent.ACTION_SEND).apply {
                            type = "text/plain"
                            putExtra(Intent.EXTRA_SUBJECT, "Aura Player crash report")
                            putExtra(Intent.EXTRA_TEXT, report)
                        }
                        startActivity(Intent.createChooser(share, labels.shareReport))
                    },
                    onContinue = {
                        getSharedPreferences(CRASH_PREFS, MODE_PRIVATE).edit()
                            .remove(KEY_REPORT)
                            .remove(KEY_TIME)
                            .apply()
                        startActivity(
                            Intent(this@CrashActivity, MainActivity::class.java).addFlags(
                                Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_NEW_TASK,
                            ),
                        )
                        finish()
                    },
                )
            }
        }
    }
}

@Composable
private fun CrashScreen(
    report: String,
    labels: UiStrings,
    onCopy: () -> Unit,
    onShare: () -> Unit,
    onContinue: () -> Unit,
) {
    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(
                Brush.verticalGradient(
                    listOf(Color(0xFF070B14), Color(0xFF0B1730), Color(0xFF07101F)),
                ),
            ),
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
        ) {
            Text(
                text = labels.crashTitle,
                style = MaterialTheme.typography.headlineMedium,
                color = Color.White,
            )
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = labels.crashMessage,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(modifier = Modifier.height(16.dp))

            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(containerColor = Color(0xFF111A2C)),
            ) {
                Text(
                    text = report,
                    modifier = Modifier
                        .padding(14.dp)
                        .horizontalScroll(rememberScrollState()),
                    color = Color(0xFFD7E6FF),
                    fontFamily = FontFamily.Monospace,
                    fontSize = 11.sp,
                )
            }

            Spacer(modifier = Modifier.height(16.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Button(onClick = onCopy, modifier = Modifier.weight(1f)) {
                    Text(text = labels.copyReport)
                }
                Spacer(modifier = Modifier.width(8.dp))
                OutlinedButton(onClick = onShare, modifier = Modifier.weight(1f)) {
                    Text(text = labels.shareReport)
                }
            }
            Spacer(modifier = Modifier.height(12.dp))
            Button(
                onClick = onContinue,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text(text = labels.continueLabel)
            }
        }
    }
}
