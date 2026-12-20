package com.naanaa.companion

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import kotlin.concurrent.thread

/**
 * لوحة صلاحيات رفيق نعناع: كل صلاحية بزر منح واضح وحالة حقيقية،
 * وربط بخادم نعناع، وتشغيل/إيقاف، وإيقاف طارئ. لا شيء يعمل قبل منحك.
 */
class MainActivity : Activity() {
    private lateinit var status: TextView
    private val runtimePerms = linkedMapOf(
        "الإشعارات" to Manifest.permission.POST_NOTIFICATIONS,
        "الميكروفون والمناداة" to Manifest.permission.RECORD_AUDIO,
        "الكاميرا" to Manifest.permission.CAMERA,
        "الموقع" to Manifest.permission.ACCESS_FINE_LOCATION,
        "جهات الاتصال" to Manifest.permission.READ_CONTACTS,
        "إرسال SMS" to Manifest.permission.SEND_SMS,
        "الاتصال" to Manifest.permission.CALL_PHONE,
        "الصور والملفات" to Manifest.permission.READ_MEDIA_IMAGES
    )

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val prefs = Net.prefs(this)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setPadding(40, 40, 40, 40)
        }
        fun label(t: String, size: Float = 17f) = TextView(this).apply {
            text = t; textSize = size; setPadding(0, 18, 0, 6)
        }
        fun btn(t: String, fn: () -> Unit) = Button(this).apply {
            text = t; setOnClickListener { fn() }
        }

        root.addView(label("🌿 رفيق نعناع — صلاحيات كاملة بموافقتك", 24f))
        status = label(""); root.addView(status)

        val serverInput = EditText(this).apply {
            hint = "رابط خادم نعناع"; setText(Net.server(this@MainActivity))
        }
        val tokenInput = EditText(this).apply {
            hint = "الصق توكن جلسة نعناع"; setText(Net.token(this@MainActivity))
        }
        root.addView(serverInput); root.addView(tokenInput)
        root.addView(btn("حفظ الربط واختباره") {
            prefs.edit().putString("server", serverInput.text.toString().trim())
                .putString("token", tokenInput.text.toString().trim())
                .putBoolean("emergency_stop", false).apply()
            thread {
                val msg = try { Net.heartbeat(this); "✅ متصل بخادم نعناع، وأُرسلت حالة الصلاحيات." }
                catch (e: Exception) { "تعذر الاتصال بالخادم: ${e.message}. تأكد أن نعناع يعمل في Termux." }
                runOnUiThread { status.text = msg; refresh() }
            }
        })

        root.addView(label("منح الصلاحيات (كل واحدة بضغطة منك)", 20f))
        for ((name, perm) in runtimePerms) {
            root.addView(btn("منح: $name") {
                if (Build.VERSION.SDK_INT >= 23) requestPermissions(arrayOf(perm), 1)
            })
        }
        root.addView(btn("تفعيل التحكم بالشاشة (إمكانية الوصول)") {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        })
        root.addView(btn("تفعيل قراءة الإشعارات") {
            startActivity(Intent("android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS"))
        })
        root.addView(btn("منح كل الصلاحيات دفعة واحدة") {
            if (Build.VERSION.SDK_INT >= 23)
                requestPermissions(runtimePerms.values.toTypedArray(), 2)
        })
        root.addView(btn("استثناء من توفير البطارية (تشغيل خلفي ثابت)") {
            try {
                startActivity(Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS,
                    Uri.parse("package:$packageName")))
            } catch (_: Exception) {
                startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
            }
        })

        root.addView(label("التشغيل", 20f))
        root.addView(btn("تشغيل الرفيق في الخلفية") {
            prefs.edit().putBoolean("emergency_stop", false)
                .putBoolean("autostart", true).apply()
            val svc = Intent(this, CompanionService::class.java)
            if (Build.VERSION.SDK_INT >= 26) startForegroundService(svc) else startService(svc)
            status.text = "يعمل الرفيق بإشعار ظاهر، ويبدأ وحده بعد إعادة تشغيل الجوال."
        })
        root.addView(btn("تفعيل المناداة: يا نعناع (استماع بمؤشر أحمر)") {
            prefs.edit().putBoolean("wake_enabled", true).apply()
            val svc = Intent(this, CompanionService::class.java)
            if (Build.VERSION.SDK_INT >= 26) startForegroundService(svc) else startService(svc)
            status.text = "المناداة مفعّلة: إشعار أحمر أثناء الاستماع، والمناداة ليست موافقة على أمر حساس."
            refresh()
        })
        root.addView(btn("إيقاف المناداة") {
            prefs.edit().putBoolean("wake_enabled", false).apply()
            status.text = "أُوقفت المناداة."; refresh()
        })
        root.addView(btn("🛑 إيقاف طارئ: أوقف كل شيء الآن") {
            prefs.edit().putBoolean("emergency_stop", true)
                .putBoolean("wake_enabled", false).apply()
            stopService(Intent(this, CompanionService::class.java))
            status.text = "توقف الرفيق كاملًا. للتحكم بالشاشة أوقف خدمته أيضًا من إعدادات إمكانية الوصول."
            refresh()
        })
        root.addView(label("لا يفتح الرفيق قفل الجوال أبدًا، ولا يرسل أو يدفع أو يحذف دون موافقتك الصريحة المسجلة في نعناع.", 15f))
        setContentView(ScrollView(this).apply { addView(root) })
        refresh()
    }

    override fun onResume() { super.onResume(); if (::status.isInitialized) refresh() }
    override fun onRequestPermissionsResult(
        requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults); refresh()
    }

    private fun refresh() {
        val p = Net.permissions(this)
        fun mark(k: String) = if (p.optBoolean(k)) "✅" else "⬜"
        status.text = "حالة الصلاحيات الحقيقية:\n" +
            "${mark("accessibility")} التحكم بالشاشة  ${mark("notification_listener")} قراءة الإشعارات\n" +
            "${mark("notifications")} إشعارات  ${mark("microphone")} ميكروفون  ${mark("camera")} كاميرا\n" +
            "${mark("location")} موقع  ${mark("contacts")} جهات  ${mark("sms")} SMS  ${mark("call")} اتصال\n" +
            "${mark("media")} ملفات  ${mark("wake_enabled")} مناداة" +
            if (p.optBoolean("emergency_stop")) "\n🛑 الإيقاف الطارئ مفعّل" else ""
    }
}
