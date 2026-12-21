package com.naanaa.app

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.app.DownloadManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.Settings
import android.media.MediaRecorder
import android.util.Base64
import java.io.File
import java.security.MessageDigest
import java.security.SecureRandom
import android.view.Gravity
import android.view.View
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.PermissionRequest
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

/**
 * تطبيق نعناع الرئيسي (APK حقيقي، ليس ويب/PWA).
 * يفتح واجهة نعناع الحديثة من خادمه المحلي على الجهاز نفسه
 * (افتراضيًا http://127.0.0.1:8765 حيث يعمل خادم Termux)،
 * عنوان الخادم لا يُسأل عنه إلا من زر شاشة الخطأ عند تعذر الاتصال.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var errorBox: LinearLayout
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private var recorder: MediaRecorder? = null
    private var recordFile: File? = null
    private var recordStarted: Long = 0
    private fun stopRecorderQuietly() { try { recorder?.reset() } catch (_: Exception) {}; try { recorder?.release() } catch (_: Exception) {}; recorder = null }
    private val prefs by lazy { getSharedPreferences("naanaa", MODE_PRIVATE) }
    private val defaultUrl = "http://127.0.0.1:8765"
    private fun serverUrl() = prefs.getString("server_url", defaultUrl) ?: defaultUrl

    /** جسر أندرويد الأصلي: جلسة ثابتة في SharedPreferences وإشعارات أصلية. */
    inner class AndroidBridge {
        @JavascriptInterface fun getSession(): String = prefs.getString("session_json", "{}") ?: "{}"
        @JavascriptInterface fun saveSession(json: String) { prefs.edit().putString("session_json", json).apply() }
        @JavascriptInterface fun clearSession() { prefs.edit().remove("session_json").apply() }
        /** هوية الجهاز التلقائية: بصمة ثابتة + مفتاح سري يولد مرة ويحفظ على الجهاز فقط. */
        @JavascriptInterface fun getDeviceIdentity(): String {
            var key = prefs.getString("device_key", null)
            if (key.isNullOrEmpty()) {
                val bytes = ByteArray(32); SecureRandom().nextBytes(bytes)
                key = bytes.joinToString("") { "%02x".format(it) }
                prefs.edit().putString("device_key", key).apply()
            }
            val androidId = Settings.Secure.getString(contentResolver, Settings.Secure.ANDROID_ID) ?: "unknown"
            val fpRaw = "naanaa-apk|" + androidId + "|" + Build.MANUFACTURER + "|" + Build.MODEL
            val fp = MessageDigest.getInstance("SHA-256").digest(fpRaw.toByteArray())
                .joinToString("") { "%02x".format(it) }
            val model = Build.MODEL ?: ""
            val name = if (model.startsWith("SM-S908")) "S22 Ultra القائد"
                       else (Build.MANUFACTURER + " " + model).trim().ifEmpty { "جهاز نعناع" }
            fun esc(s: String) = s.replace("\\", "\\\\").replace("\"", "\\\"")
            return "{\"fingerprint\":\"" + fp + "\",\"device_key\":\"" + key +
                   "\",\"device_name\":\"" + esc(name) + "\"}"
        }
        @JavascriptInterface fun notificationState(): String =
            if (Build.VERSION.SDK_INT < 33 || checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED)
                "مفعّلة" else "لم تُمنح بعد من أندرويد"
        @JavascriptInterface fun notify(title: String, body: String) { runOnUiThread { showNativeNotification(title, body) } }
        /** تسجيل أصلي داخل APK، لا يعتمد على MediaRecorder داخل WebView. */
        @JavascriptInterface fun startRecording(): String {
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED)
                return "{\"ok\":false,\"error\":\"إذن الميكروفون غير ممنوح؛ فعّله من إعدادات التطبيق\"}"
            return try {
                stopRecorderQuietly()
                val f = File(cacheDir, "naanaa-voice.m4a"); if (f.exists()) f.delete()
                val r = if (Build.VERSION.SDK_INT >= 31) MediaRecorder(this@MainActivity) else @Suppress("DEPRECATION") MediaRecorder()
                r.setAudioSource(MediaRecorder.AudioSource.MIC)
                r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
                r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
                r.setAudioEncodingBitRate(64000); r.setAudioSamplingRate(44100)
                r.setMaxDuration(300000); r.setOutputFile(f.absolutePath); r.prepare(); r.start()
                recorder = r; recordFile = f; recordStarted = System.currentTimeMillis()
                "{\"ok\":true}"
            } catch (e: Exception) { stopRecorderQuietly(); "{\"ok\":false,\"error\":\"تعذر بدء الميكروفون: " + (e.message ?: "") + "\"}" }
        }
        @JavascriptInterface fun stopRecording(): String {
            val f = recordFile ?: return "{\"ok\":false,\"error\":\"لا تسجيل جارٍ\"}"
            val dur = ((System.currentTimeMillis() - recordStarted) / 1000).toInt().coerceAtLeast(1)
            return try {
                recorder?.stop(); stopRecorderQuietly()
                if (!f.exists() || f.length() == 0L) return "{\"ok\":false,\"error\":\"التسجيل فارغ، حاول مجددًا\"}"
                val b64 = Base64.encodeToString(f.readBytes(), Base64.NO_WRAP); f.delete()
                "{\"ok\":true,\"duration\":" + dur + ",\"mime\":\"audio/mp4\",\"audio_base64\":\"" + b64 + "\"}"
            } catch (e: Exception) { stopRecorderQuietly(); "{\"ok\":false,\"error\":\"تعذر إيقاف التسجيل، سجل ثانية على الأقل\"} " }
        }
    }

    private fun showNativeNotification(title: String, body: String) {
        if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            // الصلاحيات تُطلب مرة واحدة عند أول تثبيت وتحفظ؛ لا إعادة طلب عند كل ضغط.
            Toast.makeText(this, "إذن الإشعارات غير ممنوح؛ فعّله من إعدادات التطبيق إن أردته", Toast.LENGTH_LONG).show()
            return
        }
        val nm = getSystemService(NotificationManager::class.java)
        if (Build.VERSION.SDK_INT >= 26) nm.createNotificationChannel(
            NotificationChannel("naanaa", "نعناع", NotificationManager.IMPORTANCE_DEFAULT))
        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP }
        val pi = PendingIntent.getActivity(this, 1, intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val n = android.app.Notification.Builder(this, "naanaa")
            .setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle(title).setContentText(body)
            .setStyle(android.app.Notification.BigTextStyle().bigText(body))
            .setContentIntent(pi).setAutoCancel(true).build()
        nm.notify((System.currentTimeMillis() % 100000).toInt(), n)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val root = FrameLayout(this)
        web = WebView(this)
        root.addView(web, FrameLayout.LayoutParams(-1, -1))
        errorBox = buildErrorBox()
        errorBox.visibility = View.GONE
        root.addView(errorBox, FrameLayout.LayoutParams(-1, -1))
        setContentView(root)
        setupWebView()
        requestCorePermissions()
        web.loadUrl(serverUrl())
    }

    private fun buildErrorBox(): LinearLayout {
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            setBackgroundColor(Color.parseColor("#0d2818"))
            setPadding(64, 64, 64, 64)
        }
        box.addView(TextView(this).apply {
            text = "🌿 نعناع"
            textSize = 34f
            setTextColor(Color.parseColor("#d4af37"))
            gravity = Gravity.CENTER
        })
        box.addView(TextView(this).apply {
            text = "خادم نعناع لا يعمل الآن على هذا الجهاز.\nافتح Termux واتركه يعمل، ثم اضغط إعادة المحاولة.\nالعنوان الحالي: ${serverUrl()}"
            textSize = 17f
            setTextColor(Color.WHITE)
            gravity = Gravity.CENTER
            setPadding(0, 40, 0, 40)
        })
        box.addView(Button(this).apply {
            text = "إعادة المحاولة"
            setOnClickListener { errorBox.visibility = View.GONE; web.loadUrl(serverUrl()) }
        })
        box.addView(Button(this).apply {
            text = "تغيير عنوان الخادم"
            setOnClickListener { askServerUrl() }
        })
        return box
    }

    private fun askServerUrl() {
        val input = EditText(this).apply { setText(serverUrl()); setSingleLine(true) }
        AlertDialog.Builder(this)
            .setTitle("عنوان خادم نعناع")
            .setMessage("مثال: http://127.0.0.1:8765 على نفس الجهاز، أو عنوان Tailscale/Windows الدائم.")
            .setView(input)
            .setPositiveButton("حفظ وفتح") { _, _ ->
                val u = input.text.toString().trim().ifEmpty { defaultUrl }
                prefs.edit().putString("server_url", u).apply()
                errorBox.visibility = View.GONE
                web.loadUrl(u)
            }
            .setNegativeButton("إلغاء", null)
            .show()
    }

    private fun setupWebView() {
        val s = web.settings
        s.javaScriptEnabled = true
        s.domStorageEnabled = true
        s.databaseEnabled = true
        s.mediaPlaybackRequiresUserGesture = false
        s.allowFileAccess = true
        s.allowContentAccess = true
        s.cacheMode = WebSettings.LOAD_DEFAULT
        s.mixedContentMode = WebSettings.MIXED_CONTENT_ALWAYS_ALLOW
        CookieManager.getInstance().setAcceptCookie(true)
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, true)
        web.addJavascriptInterface(AndroidBridge(), "NaanaaAndroid")
        web.webViewClient = object : WebViewClient() {
            override fun onReceivedError(view: WebView, req: WebResourceRequest, err: WebResourceError) {
                if (req.isForMainFrame) errorBox.visibility = View.VISIBLE
            }
            override fun shouldOverrideUrlLoading(view: WebView, req: WebResourceRequest): Boolean {
                val u = req.url.toString()
                // روابط نعناع المحلية تبقى داخل التطبيق؛ الخارجية تفتح في المتصفح.
                val host = req.url.host ?: ""
                val local = host == "127.0.0.1" || host == "localhost" ||
                    u.startsWith(serverUrl()) || host.endsWith(".ts.net")
                if (!local && (u.startsWith("http://") || u.startsWith("https://"))) {
                    startActivity(Intent(Intent.ACTION_VIEW, req.url))
                    return true
                }
                return false
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onPermissionRequest(request: PermissionRequest) {
                // الميكروفون/الكاميرا داخل الواجهة بعد منح صلاحية أندرويد.
                runOnUiThread { request.grant(request.resources) }
            }
            override fun onShowFileChooser(
                view: WebView, callback: ValueCallback<Array<Uri>>,
                params: FileChooserParams
            ): Boolean {
                fileCallback?.onReceiveValue(null)
                fileCallback = callback
                val intent = params.createIntent()
                return try {
                    @Suppress("DEPRECATION")
                    startActivityForResult(intent, 42); true
                } catch (e: Exception) {
                    fileCallback = null; false
                }
            }
        }
        web.setDownloadListener { url, _, contentDisposition, mime, _ ->
            try {
                val req = DownloadManager.Request(Uri.parse(url))
                req.setMimeType(mime)
                req.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                val name = android.webkit.URLUtil.guessFileName(url, contentDisposition, mime)
                req.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name)
                (getSystemService(DOWNLOAD_SERVICE) as DownloadManager).enqueue(req)
                Toast.makeText(this, "بدأ التنزيل: $name", Toast.LENGTH_SHORT).show()
            } catch (e: Exception) {
                startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
            }
        }
    }

    private fun requestCorePermissions() {
        // تُطلب كل الصلاحيات مرة واحدة فقط عند أول تثبيت، ويحفظ أن الطلب تم
        // سواء منحها أبو الحسن أو رفض بعضها، فلا تظهر طلبات جديدة عند كل فتح/تحديث.
        if (prefs.getBoolean("permissions_asked_once", false)) return
        val wanted = mutableListOf(
            Manifest.permission.RECORD_AUDIO,
            Manifest.permission.CAMERA,
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_COARSE_LOCATION
        )
        if (Build.VERSION.SDK_INT >= 33) {
            wanted.add(Manifest.permission.POST_NOTIFICATIONS)
            wanted.add(Manifest.permission.READ_MEDIA_IMAGES)
            wanted.add(Manifest.permission.READ_MEDIA_VIDEO)
            wanted.add(Manifest.permission.READ_MEDIA_AUDIO)
        }
        val missing = wanted.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        prefs.edit().putBoolean("permissions_asked_once", true).apply()
        if (missing.isNotEmpty()) requestPermissions(missing.toTypedArray(), 7)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 42) {
            val uris = when {
                resultCode != RESULT_OK || data == null -> null
                data.clipData != null -> Array(data.clipData!!.itemCount) { data.clipData!!.getItemAt(it).uri }
                data.data != null -> arrayOf(data.data!!)
                else -> null
            }
            fileCallback?.onReceiveValue(uris)
            fileCallback = null
        }
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (::web.isInitialized && web.canGoBack()) web.goBack()
        else @Suppress("DEPRECATION") super.onBackPressed()
    }

    override fun onPause() { super.onPause(); CookieManager.getInstance().flush() }

    override fun onDestroy() {
        stopRecorderQuietly()
        if (::web.isInitialized) web.destroy()
        super.onDestroy()
    }
}
