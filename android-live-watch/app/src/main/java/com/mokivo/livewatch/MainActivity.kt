package com.mokivo.livewatch

import android.Manifest
import android.app.Activity
import android.content.pm.PackageManager
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Bundle
import android.text.InputType
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.Base64
import java.util.concurrent.Executors

class MainActivity : Activity() {
    private val executor = Executors.newSingleThreadExecutor()
    private lateinit var server: EditText
    private lateinit var username: EditText
    private lateinit var password: EditText
    private lateinit var status: TextView
    private var sessionTicket = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (android.os.Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 7302)
        }
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(28, 36, 28, 24)
        }
        fun field(hintText: String, value: String = "", type: Int = InputType.TYPE_CLASS_TEXT): EditText {
            val edit = EditText(this)
            edit.hint = hintText
            edit.setText(value)
            edit.inputType = type
            edit.textSize = 16f
            edit.layoutParams = LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT)
            root.addView(edit)
            return edit
        }
        root.addView(TextView(this).apply {
            text = "MOKIVO · LIVE WATCH"
            textSize = 22f
            setPadding(0, 0, 0, 12)
        })
        root.addView(TextView(this).apply {
            text = "Start an explicit screen-sharing session, then switch to Instagram. Mokivo samples visual frames so Jarvis can study Reel hooks, layouts and editing. A persistent notification stays visible while capture is running."
            textSize = 14f
            setPadding(0, 0, 0, 18)
        })
        server = field("Mokivo server URL", intent?.data?.getQueryParameter("server") ?: "https://mokivo-ai-test.onrender.com", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI)
        username = field("Mokivo dashboard username", "admin")
        password = field("Test service ADMIN_KEY (not Instagram password)", "", InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_PASSWORD)
        root.addView(Button(this).apply {
            text = "Start screen sharing"
            setOnClickListener { startSession() }
        })
        root.addView(Button(this).apply {
            text = "Stop Live Watch"
            setOnClickListener {
                stopService(Intent(this@MainActivity, LiveWatchService::class.java).setAction(LiveWatchService.ACTION_STOP))
                status.text = "Stop requested. Check the notification to confirm capture has ended."
            }
        })
        status = TextView(this).apply {
            text = "Not sharing. Your screen is not captured until you press Start and approve Android's screen-capture prompt."
            textSize = 14f
            setPadding(0, 18, 0, 0)
        }
        root.addView(status)
        setContentView(root)
    }

    override fun onNewIntent(intent: Intent?) {
        super.onNewIntent(intent)
        setIntent(intent)
        val suppliedServer = intent?.data?.getQueryParameter("server")
        if (suppliedServer != null && ::server.isInitialized) server.setText(suppliedServer)
    }

    private fun startSession() {
        val base = server.text.toString().trim().trimEnd('/')
        val user = username.text.toString().trim()
        val pass = password.text.toString()
        if (!base.startsWith("https://") || user.isBlank() || pass.isBlank()) {
            status.text = "Enter the HTTPS Mokivo URL, dashboard username and password."
            return
        }
        status.text = "Connecting securely to Mokivo…"
        executor.execute {
            try {
                val connection = (URL(base + "/api/jarvis/live-watch/start").openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 20000
                    readTimeout = 20000
                    doOutput = true
                    setRequestProperty("Authorization", "Basic " + Base64.getEncoder().encodeToString((user + ":" + pass).toByteArray()))
                    setRequestProperty("Content-Type", "application/json")
                    setRequestProperty("Accept", "application/json")
                    setRequestProperty("User-Agent", "Mokivo-Live-Watch-Android/1.1")
                    setRequestProperty("X-Mokivo-Client", "android-live-watch")
                }
                connection.outputStream.use { it.write("{}".toByteArray()) }
                val code = connection.responseCode
                val response = (if (code in 200..299) connection.inputStream else connection.errorStream)
                    ?.bufferedReader()?.use { it.readText() } ?: ""
                connection.disconnect()
                if (code !in 200..299) {
                    val detail = try {
                        val json = JSONObject(response)
                        json.optString("detail").ifBlank { json.optString("message") }.ifBlank { response }
                    } catch (_: Exception) { response }
                    val safeDetail = detail.replace(Regex("<[^>]*>"), " ").replace(Regex("\\s+"), " ").trim().take(220)
                    throw IllegalStateException("Mokivo HTTP $code" + if (safeDetail.isNotBlank()) ": $safeDetail" else ". Empty server response.")
                }
                sessionTicket = JSONObject(response).getString("ticket")
                runOnUiThread {
                    status.text = "Approve Android's screen capture prompt to begin."
                    val manager = getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
                    startActivityForResult(manager.createScreenCaptureIntent(), REQUEST_CAPTURE)
                }
            } catch (e: Exception) {
                runOnUiThread { status.text = "Could not connect: " + (e.message ?: e.javaClass.simpleName) }
            }
        }
    }

    @Deprecated("Activity result callback")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != REQUEST_CAPTURE) return
        if (resultCode != RESULT_OK || data == null) {
            status.text = "Screen sharing was not approved. Nothing is being captured."
            return
        }
        val intent = Intent(this, LiveWatchService::class.java).apply {
            putExtra(LiveWatchService.EXTRA_RESULT_CODE, resultCode)
            putExtra(LiveWatchService.EXTRA_RESULT_DATA, data)
            putExtra(LiveWatchService.EXTRA_SERVER, server.text.toString().trim().trimEnd('/'))
            putExtra(LiveWatchService.EXTRA_TICKET, sessionTicket)
            action = LiveWatchService.ACTION_START
        }
        startForegroundService(intent)
        status.text = "Live Watch started. Switch to Instagram. Use the persistent notification or this app to stop."
    }

    companion object { private const val REQUEST_CAPTURE = 7301 }
}
