package com.naanaa.companion

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build

/** إقلاع تلقائي بعد إعادة تشغيل الجوال إن فعّله أبو الحسن ولم يوقف الرفيق طارئًا. */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        if (intent?.action != Intent.ACTION_BOOT_COMPLETED) return
        if (Net.stopped(context)) return
        if (!Net.prefs(context).getBoolean("autostart", true)) return
        val svc = Intent(context, CompanionService::class.java)
        if (Build.VERSION.SDK_INT >= 26) context.startForegroundService(svc)
        else context.startService(svc)
    }
}
