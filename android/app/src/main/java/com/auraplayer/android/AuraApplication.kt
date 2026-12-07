package com.auraplayer.android

import android.app.Application
import android.content.Context
import android.os.Build
import android.util.Log
import java.io.PrintWriter
import java.io.StringWriter

class AuraApplication : Application() {
    override fun onCreate() {
        val crashPrefs = getSharedPreferences(CRASH_PREFS, Context.MODE_PRIVATE)
        if (crashPrefs.getInt(KEY_VERSION, -1) != BuildConfig.VERSION_CODE) {
            crashPrefs.edit()
                .clear()
                .putInt(KEY_VERSION, BuildConfig.VERSION_CODE)
                .apply()
        }

        MediaLibrary(this).clearArchiveCache()

        val previous = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler(CrashHandler(this, previous))
        super.onCreate()
    }
}

private class CrashHandler(
    private val context: Context,
    private val previous: Thread.UncaughtExceptionHandler?,
) : Thread.UncaughtExceptionHandler {
    override fun uncaughtException(thread: Thread, error: Throwable) {
        try {
            val sw = StringWriter()
            error.printStackTrace(PrintWriter(sw))
            val report = buildString {
                appendLine("Aura Player crash report")
                appendLine("Device: ${Build.MANUFACTURER} ${Build.MODEL}")
                appendLine("Android: ${Build.VERSION.RELEASE} (SDK ${Build.VERSION.SDK_INT})")
                appendLine("App: ${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})")
                appendLine()
                append(sw.toString())
            }
            context.getSharedPreferences(CRASH_PREFS, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_REPORT, report)
                .putLong(KEY_TIME, System.currentTimeMillis())
                .apply()
            Log.e(TAG, "Saved crash report:\n$report")
        } catch (e: Throwable) {
            Log.e(TAG, "Could not save crash report", e)
        }

        if (previous != null) {
            previous.uncaughtException(thread, error)
        } else {
            android.os.Process.killProcess(android.os.Process.myPid())
            kotlin.system.exitProcess(1)
        }
    }

    private companion object {
        const val TAG = "AuraCrash"
    }
}

const val CRASH_PREFS = "aura_crash"
const val KEY_REPORT = "last_report"
const val KEY_TIME = "last_time"
const val KEY_VERSION = "last_version"
