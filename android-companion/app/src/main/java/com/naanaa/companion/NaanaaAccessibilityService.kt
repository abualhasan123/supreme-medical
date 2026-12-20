package com.naanaa.companion

import android.accessibilityservice.AccessibilityService
import android.app.KeyguardManager
import android.content.Context
import android.os.Bundle
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

/**
 * رفيق نعناع: ينفذ إجراءات شاشة معتمدة فقط من خادم نعناع المحلي.
 * - لا تجاوز لقفل الشاشة: إن كان مقفلًا يعيد blocked_locked.
 * - كل إجراء حساس يدخل القائمة بموافقة صريحة مسجلة في الخادم.
 * - أبو الحسن يفعّل الخدمة ويوقفها يدويًا من إعدادات أندرويد.
 */
class NaanaaAccessibilityService : AccessibilityService() {
    @Volatile private var running = false

    override fun onServiceConnected() {
        running = true
        thread(name = "naanaa-poll") { pollLoop() }
    }

    override fun onInterrupt() {}
    override fun onDestroy() { running = false; super.onDestroy() }
    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}

    private fun prefs() = getSharedPreferences("naanaa", Context.MODE_PRIVATE)
    private fun server() = prefs().getString("server", "http://127.0.0.1:8765")!!
    private fun token() = prefs().getString("token", "")!!

    private fun http(method: String, path: String, body: String? = null): String {
        val c = URL(server() + path).openConnection() as HttpURLConnection
        c.requestMethod = method
        c.setRequestProperty("Content-Type", "application/json")
        c.setRequestProperty("Authorization", "Bearer " + token())
        c.connectTimeout = 4000; c.readTimeout = 8000
        if (body != null) { c.doOutput = true; c.outputStream.use { it.write(body.toByteArray()) } }
        return c.inputStream.bufferedReader().readText()
    }

    private fun pollLoop() {
        while (running) {
            try {
                if (token().isNotEmpty()) {
                    http("POST", "/api/phone/companion/heartbeat", "{}")
                    val data = JSONObject(http("GET", "/api/phone/actions/pending"))
                    val actions = data.optJSONArray("actions")
                    if (actions != null) for (i in 0 until actions.length()) {
                        val a = actions.getJSONObject(i)
                        val result = perform(a)
                        http("POST", "/api/phone/actions/${a.getString("id")}/complete",
                            JSONObject(result).toString())
                    }
                }
            } catch (_: Exception) { /* الخادم غير متاح الآن؛ أعيد المحاولة */ }
            Thread.sleep(3000)
        }
    }

    private fun locked(): Boolean =
        (getSystemService(Context.KEYGUARD_SERVICE) as KeyguardManager).isKeyguardLocked

    private fun perform(a: JSONObject): Map<String, Any> {
        if (locked()) return mapOf("ok" to false, "status" to "blocked_locked",
            "detail" to "الجوال مقفل؛ لا أتجاوز القفل. افتحه بنفسك ثم أعد الطلب.")
        val op = a.optString("op"); val text = a.optString("text")
        val ok = when (op) {
            "back" -> performGlobalAction(GLOBAL_ACTION_BACK)
            "home" -> performGlobalAction(GLOBAL_ACTION_HOME)
            "recents" -> performGlobalAction(GLOBAL_ACTION_RECENTS)
            "scroll" -> rootInActiveWindow?.performAction(AccessibilityNodeInfo.ACTION_SCROLL_FORWARD) ?: false
            "click_text" -> clickByText(text)
            "type_text" -> typeIntoFocused(text)
            "read_screen" -> true
            else -> false
        }
        val out = mutableMapOf<String, Any>("ok" to ok,
            "status" to if (ok) "done" else "failed",
            "detail" to if (ok) "نفذت: $op" else "تعذر تنفيذ: $op")
        if (op == "read_screen") out["screen_text"] = screenText().take(4000)
        return out
    }

    private fun clickByText(text: String): Boolean {
        val root = rootInActiveWindow ?: return false
        val nodes = root.findAccessibilityNodeInfosByText(text)
        for (n in nodes) {
            var cur: AccessibilityNodeInfo? = n
            while (cur != null) {
                if (cur.isClickable) return cur.performAction(AccessibilityNodeInfo.ACTION_CLICK)
                cur = cur.parent
            }
        }
        return false
    }

    private fun typeIntoFocused(text: String): Boolean {
        val node = rootInActiveWindow?.findFocus(AccessibilityNodeInfo.FOCUS_INPUT) ?: return false
        val args = Bundle().apply {
            putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, text)
        }
        return node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)
    }

    private fun screenText(): String {
        val sb = StringBuilder()
        fun walk(n: AccessibilityNodeInfo?) {
            if (n == null || sb.length > 4000) return
            n.text?.let { if (it.isNotBlank()) sb.append(it).append('\n') }
            for (i in 0 until n.childCount) walk(n.getChild(i))
        }
        walk(rootInActiveWindow)
        return sb.toString()
    }
}
