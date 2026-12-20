package com.naanaa.companion

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView

/** شاشة إعداد بسيطة: توكن نعناع + زر فتح إعدادات إمكانية الوصول. */
class MainActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val prefs = getSharedPreferences("naanaa", Context.MODE_PRIVATE)
        val tokenInput = EditText(this).apply {
            hint = "الصق توكن جلسة نعناع"
            setText(prefs.getString("token", ""))
        }
        val status = TextView(this).apply {
            text = "رفيق نعناع ينفذ إجراءات شاشة وافقت عليها فقط، ولا يفتح قفل الجوال."
        }
        val save = Button(this).apply {
            text = "حفظ التوكن"
            setOnClickListener {
                prefs.edit().putString("token", tokenInput.text.toString().trim()).apply()
                status.text = "حُفظ التوكن على هذا الجوال فقط."
            }
        }
        val openSettings = Button(this).apply {
            text = "فتح إعدادات إمكانية الوصول لتفعيل الرفيق"
            setOnClickListener {
                startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            }
        }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 48, 48, 48)
            addView(status); addView(tokenInput); addView(save); addView(openSettings)
        })
    }
}
