package com.naanaa.companion

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.provider.Settings
import android.provider.MediaStore
import android.provider.CallLog
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/** ربط آمن بخادم نعناع: توكن جلسة أبو الحسن على جهازه فقط، ولا أسرار في الكود. */
object Net {
    fun prefs(c: Context) = c.getSharedPreferences("naanaa", Context.MODE_PRIVATE)
    fun server(c: Context) = prefs(c).getString("server", "http://127.0.0.1:8765")!!.trimEnd('/')
    fun token(c: Context) = prefs(c).getString("token", "")!!
    fun stopped(c: Context) = prefs(c).getBoolean("emergency_stop", false)

    fun http(c: Context, method: String, path: String, body: String? = null): String {
        val conn = URL(server(c) + path).openConnection() as HttpURLConnection
        conn.requestMethod = method
        conn.setRequestProperty("Content-Type", "application/json")
        conn.setRequestProperty("Authorization", "Bearer " + token(c))
        conn.connectTimeout = 4000; conn.readTimeout = 8000
        if (body != null) { conn.doOutput = true; conn.outputStream.use { it.write(body.toByteArray()) } }
        val stream = if (conn.responseCode in 200..299) conn.inputStream else conn.errorStream
        return stream?.bufferedReader()?.readText() ?: ""
    }

    /** حالة الصلاحيات الحقيقية كما منحها أبو الحسن في أندرويد. */
    fun permissions(c: Context): JSONObject {
        fun granted(p: String) =
            c.checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED
        val a11y = Settings.Secure.getString(
            c.contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES) ?: ""
        val notif = Settings.Secure.getString(
            c.contentResolver, "enabled_notification_listeners") ?: ""
        return JSONObject()
            .put("accessibility", a11y.contains("com.naanaa.companion"))
            .put("notification_listener", notif.contains("com.naanaa.companion"))
            .put("notifications", Build.VERSION.SDK_INT < 33 ||
                granted(Manifest.permission.POST_NOTIFICATIONS))
            .put("microphone", granted(Manifest.permission.RECORD_AUDIO))
            .put("camera", granted(Manifest.permission.CAMERA))
            .put("location", granted(Manifest.permission.ACCESS_FINE_LOCATION))
            .put("contacts", granted(Manifest.permission.READ_CONTACTS))
            .put("sms", granted(Manifest.permission.SEND_SMS))
            .put("call", granted(Manifest.permission.CALL_PHONE))
            .put("media", granted(Manifest.permission.READ_MEDIA_IMAGES) ||
                granted(Manifest.permission.READ_EXTERNAL_STORAGE))
            .put("wake_enabled", prefs(c).getBoolean("wake_enabled", false))
            .put("emergency_stop", stopped(c))
            .put("call_log", granted(Manifest.permission.READ_CALL_LOG))
            .put("version", "3.0")
    }

    /** مزامنة بيانات وصفية فقط ضمن الصلاحيات الممنوحة، لتظهر عضوية الجهاز للقائد داخل نعناع. */
    fun content(c: Context): JSONArray {
        val out = JSONArray()
        fun granted(p: String) = c.checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED
        try {
            if (granted(Manifest.permission.READ_MEDIA_IMAGES) || granted(Manifest.permission.READ_MEDIA_VIDEO)) {
                val uri = MediaStore.Files.getContentUri("external")
                val cols = arrayOf(MediaStore.Files.FileColumns.DISPLAY_NAME,
                    MediaStore.Files.FileColumns.MIME_TYPE, MediaStore.Files.FileColumns.DATE_MODIFIED)
                c.contentResolver.query(uri, cols, null, null,
                    MediaStore.Files.FileColumns.DATE_MODIFIED + " DESC")?.use { cur ->
                    var n = 0
                    while (cur.moveToNext() && n < 100) {
                        val name = cur.getString(0) ?: continue
                        val mime = cur.getString(1) ?: ""
                        val kind = when { mime.startsWith("image/") -> "photo"
                            mime.startsWith("video/") -> "video"; else -> "media" }
                        out.put(JSONObject().put("kind", kind).put("title", name)
                            .put("detail", mime).put("uri", "media:" + name)); n++
                    }
                }
            }
        } catch (_: Exception) {}
        try {
            if (granted(Manifest.permission.READ_CALL_LOG)) {
                val cols = arrayOf(CallLog.Calls.NUMBER, CallLog.Calls.TYPE, CallLog.Calls.DATE)
                c.contentResolver.query(CallLog.Calls.CONTENT_URI, cols, null, null,
                    CallLog.Calls.DATE + " DESC")?.use { cur ->
                    var n = 0
                    while (cur.moveToNext() && n < 50) {
                        out.put(JSONObject().put("kind", "call")
                            .put("title", cur.getString(0) ?: "")
                            .put("detail", "نوع=" + cur.getInt(1))
                            .put("uri", "call:" + cur.getLong(2))); n++
                    }
                }
            }
        } catch (_: Exception) {}
        return out
    }

    fun heartbeat(c: Context) {
        if (token(c).isEmpty()) return
        http(c, "POST", "/api/phone/companion/heartbeat",
            JSONObject().put("permissions", permissions(c))
                .put("content", content(c)).toString())
    }
}
