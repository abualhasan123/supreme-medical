package com.naanaa.app

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.app.DownloadManager
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.view.Gravity
import android.view.View
import android.webkit.CookieManager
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
 * ويمكن تغيير عنوان الخادم من شاشة الخطأ أو بالضغط المطوّل.
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var errorBox: LinearLayout
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private val prefs by lazy { getSharedPreferences("naanaa", MODE_PRIVATE) }
    private val defaultUrl = "http://127.0.0.1:8765"
    private fun serverUrl() = prefs.getString("server_url", defaultUrl) ?: defaultUrl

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
        web.setOnLongClickListener { askServerUrl(); true }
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
        val wanted = mutableListOf(
            Manifest.permission.RECORD_AUDIO,
            Manifest.permission.CAMERA
        )
        if (Build.VERSION.SDK_INT >= 33) wanted.add(Manifest.permission.POST_NOTIFICATIONS)
        val missing = wanted.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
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

    override fun onDestroy() {
        if (::web.isInitialized) web.destroy()
        super.onDestroy()
    }
}
