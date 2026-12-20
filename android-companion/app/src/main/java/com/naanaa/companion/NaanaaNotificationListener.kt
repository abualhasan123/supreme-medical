package com.naanaa.companion

import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import org.json.JSONObject
import kotlin.concurrent.thread

/**
 * قراءة إشعارات الجوال بعد تفعيل أبو الحسن الخدمة يدويًا من إعدادات أندرويد.
 * تُرسل ملخصات الإشعارات لخادم نعناع على جهازه فقط لتجهيز مسودات/تنبيهات،
 * ولا رد تلقائي على أي إشعار.
 */
class NaanaaNotificationListener : NotificationListenerService() {
    override fun onNotificationPosted(sbn: StatusBarNotification?) {
        if (sbn == null || Net.stopped(this)) return
        if (sbn.packageName == packageName) return
        val extras = sbn.notification.extras
        val title = extras.getCharSequence("android.title")?.toString() ?: ""
        val text = extras.getCharSequence("android.text")?.toString() ?: ""
        if (title.isBlank() && text.isBlank()) return
        thread {
            try {
                Net.http(this, "POST", "/api/phone/notifications",
                    JSONObject().put("app", sbn.packageName)
                        .put("title", title.take(200))
                        .put("text", text.take(1000)).toString())
            } catch (_: Exception) {}
        }
    }
}
