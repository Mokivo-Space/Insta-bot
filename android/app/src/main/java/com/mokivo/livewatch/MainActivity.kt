package com.mokivo.livewatch

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.content.res.ColorStateList
import android.net.Uri
import android.content.pm.PackageManager
import android.media.projection.MediaProjectionManager
import android.os.Bundle
import android.webkit.CookieManager
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import android.webkit.HttpAuthHandler
import android.widget.EditText
import android.text.InputType
import android.app.AlertDialog
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.Toast
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import org.json.JSONObject

class MainActivity : android.app.Activity() {
    private lateinit var web: WebView
    private var pendingTicket: String? = null
    private var pendingReferenceTicket: String? = null
    private var includeReelAudio = false
    private val projectionRequest = 701
    private val micRequest = 702
    private val notificationRequest = 703
    private val baseUrl = "https://mokivo-ai-test.onrender.com"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        web = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.mediaPlaybackRequiresUserGesture = false
            CookieManager.getInstance().setAcceptCookie(true)
            addJavascriptInterface(WatchBridge(), "MokivoNative")
            webViewClient = object : WebViewClient() {
                override fun onReceivedHttpAuthRequest(view: WebView?, handler: HttpAuthHandler, host: String, realm: String?) {
                    if (host != "mokivo-ai-test.onrender.com") { handler.cancel(); return }
                    val password = EditText(this@MainActivity).apply { inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD; hint = "Mokivo test-service password" }
                    AlertDialog.Builder(this@MainActivity)
                        .setTitle("Sign in to Mokivo")
                        .setMessage("Enter the admin password for the test service. It is used by this WebView's authenticated session.")
                        .setView(password)
                        .setNegativeButton("Cancel") { _, _ -> handler.cancel() }
                        .setPositiveButton("Sign in") { _, _ ->
                            val value = password.text?.toString().orEmpty()
                            if (value.isNotBlank()) handler.proceed("admin", value) else handler.cancel()
                        }.setOnCancelListener { handler.cancel() }.show()
                }
                override fun shouldOverrideUrlLoading(view: WebView?, url: String?): Boolean {
                    if (url.isNullOrBlank() || url.startsWith(baseUrl)) return false
                    return try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))); true } catch (_: Exception) { true }
                }
            }
            loadUrl("$baseUrl/jarvis")
        }
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(12, 8, 12, 10)
            setBackgroundColor(android.graphics.Color.rgb(9, 7, 10))
        }
        root.addView(web, LinearLayout.LayoutParams(-1, 0, 1f))
        val audioOption = CheckBox(this).apply {
            text = "Also let Jarvis hear Instagram Reel audio (optional)"
            isChecked = false
            setTextColor(android.graphics.Color.WHITE)
            buttonTintList = ColorStateList.valueOf(android.graphics.Color.rgb(238, 36, 67))
            setOnCheckedChangeListener { _, checked -> includeReelAudio = checked }
        }
        root.addView(audioOption, LinearLayout.LayoutParams(-1, -2))
        val watch = Button(this).apply {
            text = "▶  Watch Reels with Jarvis"
            setTextColor(android.graphics.Color.WHITE)
            backgroundTintList = ColorStateList.valueOf(android.graphics.Color.rgb(194, 18, 52))
            minHeight = 52
            setOnClickListener { requestTicket() }
        }
        root.addView(watch, LinearLayout.LayoutParams(-1, -2))
        window.statusBarColor = android.graphics.Color.rgb(9, 7, 10)
        window.navigationBarColor = android.graphics.Color.rgb(9, 7, 10)
        setContentView(root)
    }

    private inner class WatchBridge {
        @JavascriptInterface fun ticketReady(json: String) { runOnUiThread {
            try {
                val data = JSONObject(json)
                if (!data.optBoolean("ok")) {
                    Toast.makeText(this@MainActivity, data.optString("error", "Could not start Live Watch"), Toast.LENGTH_LONG).show()
                    return@runOnUiThread
                }
                pendingTicket = data.getString("ticket")
                pendingReferenceTicket = data.getString("referenceTicket")
                if (android.os.Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(this@MainActivity, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
                    ActivityCompat.requestPermissions(this@MainActivity, arrayOf(Manifest.permission.POST_NOTIFICATIONS), notificationRequest)
                } else requestMicrophoneOrProjection()
            } catch (_: Exception) { Toast.makeText(this@MainActivity, "Could not read the Jarvis session ticket.", Toast.LENGTH_LONG).show() }
        } }
    }

    private fun requestTicket() {
        web.evaluateJavascript("(async()=>{try{const [r,s]=await Promise.all([fetch('/api/jarvis/voice-ticket',{method:'POST',credentials:'same-origin'}),fetch('/api/jarvis/live-reference-ticket',{method:'POST',credentials:'same-origin'})]);const [d,e]=await Promise.all([r.json(),s.json()]);MokivoNative.ticketReady(JSON.stringify({ok:r.ok&&s.ok,ticket:d.ticket,referenceTicket:e.ticket,error:d.detail||e.detail||d.error||e.error||'Sign in to Mokivo first'}));}catch(e){MokivoNative.ticketReady(JSON.stringify({ok:false,error:String(e)}));}})()", null)
    }

    private fun requestProjection() {
        val manager = getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        startActivityForResult(manager.createScreenCaptureIntent(), projectionRequest)
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == notificationRequest) {
            if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) requestMicrophoneOrProjection()
            else { pendingTicket = null; pendingReferenceTicket = null; Toast.makeText(this, "Allow notifications so the persistent Live Watch Stop control stays visible.", Toast.LENGTH_LONG).show() }
        } else if (requestCode == micRequest) {
            if (grantResults.firstOrNull() == PackageManager.PERMISSION_GRANTED) requestProjection()
            else { pendingTicket = null; pendingReferenceTicket = null; Toast.makeText(this, "Microphone permission is needed for natural conversation.", Toast.LENGTH_LONG).show() }
        }
    }

    private fun requestMicrophoneOrProjection() {
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            ActivityCompat.requestPermissions(this, arrayOf(Manifest.permission.RECORD_AUDIO), micRequest)
        } else requestProjection()
    }

    @Deprecated("Uses the platform MediaProjection consent activity")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == projectionRequest) {
            val ticket = pendingTicket
            val referenceTicket = pendingReferenceTicket
            pendingTicket = null
            pendingReferenceTicket = null
            if (resultCode == Activity.RESULT_OK && data != null && !ticket.isNullOrBlank() && !referenceTicket.isNullOrBlank()) {
                val intent = Intent(this, LiveWatchService::class.java).apply {
                    action = LiveWatchService.ACTION_START
                    putExtra(LiveWatchService.EXTRA_TICKET, ticket)
                    putExtra(LiveWatchService.EXTRA_REFERENCE_TICKET, referenceTicket)
                    putExtra(LiveWatchService.EXTRA_INCLUDE_REEL_AUDIO, includeReelAudio)
                    putExtra(LiveWatchService.EXTRA_RESULT_CODE, resultCode)
                    putExtra(LiveWatchService.EXTRA_PROJECTION_DATA, data)
                }
                ContextCompat.startForegroundService(this, intent)
                Toast.makeText(this, "Live Watch started. Switch to Instagram; use the notification to stop.", Toast.LENGTH_LONG).show()
            } else Toast.makeText(this, "Screen sharing was cancelled.", Toast.LENGTH_SHORT).show()
        }
    }

    override fun onDestroy() {
        web.destroy()
        super.onDestroy()
    }
}
