package com.naanaa.companion

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import org.json.JSONObject
import kotlin.concurrent.thread

/**
 * خدمة رفيق نعناع الخلفية بإشعار دائم ظاهر:
 * - نبضة حالة وصلاحيات لخادم نعناع كل 10 ثوانٍ.
 * - مناداة «يا نعناع» عند تفعيلها صراحة فقط، بمؤشر إشعار أحمر أثناء الاستماع،
 *   وتُرسل المناداة والأمر للخادم؛ المناداة ليست موافقة على أي أمر حساس.
 * - الإيقاف الطارئ يوقف كل شيء فورًا.
 */
class CompanionService : Service() {
    @Volatile private var running = false
    private var recognizer: SpeechRecognizer? = null
    private val main = Handler(Looper.getMainLooper())

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (Net.stopped(this)) { stopSelf(); return START_NOT_STICKY }
        startForegroundWithNotice(listening = false)
        if (!running) {
            running = true
            thread(name = "naanaa-heartbeat") {
                while (running && !Net.stopped(this)) {
                    try { Net.heartbeat(this) } catch (_: Exception) {}
                    Thread.sleep(10000)
                }
            }
        }
        if (Net.prefs(this).getBoolean("wake_enabled", false)) main.post { startWake() }
        return START_STICKY
    }

    override fun onDestroy() {
        running = false
        main.post { recognizer?.destroy(); recognizer = null }
        super.onDestroy()
    }

    private fun startForegroundWithNotice(listening: Boolean) {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(
            "naanaa", "رفيق نعناع", NotificationManager.IMPORTANCE_LOW))
        val open = PendingIntent.getActivity(this, 0,
            Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val n: Notification = Notification.Builder(this, "naanaa")
            .setContentTitle(if (listening) "🔴 نعناع يستمع لمناداتك" else "🌿 رفيق نعناع يعمل")
            .setContentText(if (listening) "قل: يا نعناع ثم أمرك. اضغط للإيقاف من التطبيق."
                            else "متصل بخادم نعناع. اضغط للإدارة أو الإيقاف الطارئ.")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setContentIntent(open)
            .setOngoing(true)
            .build()
        if (Build.VERSION.SDK_INT >= 29) {
            val type = if (listening) ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE
                       else ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
            startForeground(1, n, type)
        } else startForeground(1, n)
    }

    private fun startWake() {
        if (!SpeechRecognizer.isRecognitionAvailable(this)) return
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) !=
            android.content.pm.PackageManager.PERMISSION_GRANTED) return
        recognizer?.destroy()
        recognizer = SpeechRecognizer.createSpeechRecognizer(this).apply {
            setRecognitionListener(object : RecognitionListener {
                override fun onResults(results: Bundle?) {
                    val text = results?.getStringArrayList(
                        SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull() ?: ""
                    if (text.contains("نعناع")) {
                        thread {
                            try {
                                Net.http(this@CompanionService, "POST", "/api/phone/wake/check",
                                    JSONObject().put("text", text).put("confirm", false).toString())
                            } catch (_: Exception) {}
                        }
                    }
                    restartWake()
                }
                override fun onError(error: Int) { restartWake() }
                override fun onReadyForSpeech(p: Bundle?) { startForegroundWithNotice(true) }
                override fun onBeginningOfSpeech() {}
                override fun onRmsChanged(r: Float) {}
                override fun onBufferReceived(b: ByteArray?) {}
                override fun onEndOfSpeech() {}
                override fun onPartialResults(p: Bundle?) {}
                override fun onEvent(t: Int, p: Bundle?) {}
            })
        }
        listenOnce()
    }

    private fun listenOnce() {
        if (!running || Net.stopped(this) ||
            !Net.prefs(this).getBoolean("wake_enabled", false)) return
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL,
                RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ar-SA")
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, false)
        }
        try { recognizer?.startListening(intent) } catch (_: Exception) { restartWake() }
    }

    private fun restartWake() {
        main.postDelayed({ listenOnce() }, 1200)
    }
}
