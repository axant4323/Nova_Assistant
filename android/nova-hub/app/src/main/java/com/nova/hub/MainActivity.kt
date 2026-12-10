package com.nova.hub

import android.annotation.SuppressLint
import android.app.Activity
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Bundle
import android.speech.RecognizerIntent
import android.webkit.JavascriptInterface
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import com.nova.hub.media.BluetoothMediaController
import com.nova.hub.media.NovaNotificationListenerService
import com.nova.hub.network.NovaApiClient
import com.nova.hub.voice.WakeWordService
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import org.json.JSONObject

class MainActivity : AppCompatActivity() {
    private val scope = CoroutineScope(Dispatchers.Main + Job())
    private val api = NovaApiClient()
    private lateinit var media: BluetoothMediaController
    private lateinit var webView: WebView

    private val wakeReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            if (intent?.action == WakeWordService.ACTION_WAKE_WORD) {
                NovaBridge().triggerVoice()
            }
        }
    }

    private val mediaMetaReceiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            val track = intent?.getStringExtra("track") ?: return
            val artist = intent.getStringExtra("artist") ?: ""
            val tEsc = JSONObject.quote(track)
            val aEsc = JSONObject.quote(artist)
            runOnUiThread {
                webView.evaluateJavascript("window.onNovaTrackUpdate($tEsc, $aEsc)", null)
            }
        }
    }

    private val voiceLauncher = registerForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        media.resumeAfterVoice()
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) == android.content.pm.PackageManager.PERMISSION_GRANTED) {
            startForegroundService(Intent(this, WakeWordService::class.java))
        }
        if (result.resultCode == Activity.RESULT_OK) {
            val matches = result.data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
            val spoken = matches?.firstOrNull()
            if (!spoken.isNullOrBlank()) {
                scope.launch {
                    val resp = api.sendCommand(rawText = spoken)
                    val msg = resp?.optString("message") ?: ""
                    if (msg.isNotEmpty()) media.speak(msg)
                }
            }
        }
    }

    inner class NovaBridge {
        @JavascriptInterface
        fun triggerVoice() {
            runOnUiThread {
                stopService(Intent(this@MainActivity, WakeWordService::class.java))
                media.pauseForVoice()
                val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                    putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                    putExtra(RecognizerIntent.EXTRA_PROMPT, "Speak to NOVA")
                }
                voiceLauncher.launch(intent)
            }
        }

        @JavascriptInterface
        fun sendRawCommand(rawText: String) {
            scope.launch {
                val resp = api.sendCommand(rawText = rawText)
                val msg = resp?.optString("message") ?: ""
                if (msg.isNotEmpty()) media.speak(msg)
            }
        }

        @JavascriptInterface
        fun sendIntent(intentName: String, confirmed: Boolean) {
            scope.launch {
                api.sendCommand(intent = intentName, confirmed = confirmed)
            }
        }

        @JavascriptInterface
        fun respondApproval(approvalId: String, approved: Boolean) {
            scope.launch {
                api.respondApproval(approvalId, approved)
            }
        }

        @JavascriptInterface
        fun mediaAction(action: String, target: String) {
            if (target == "pc") {
                val intentName = when (action) {
                    "play_pause" -> "media.play"
                    "next" -> "media.next"
                    "prev" -> "media.previous"
                    "stop" -> "media.stop"
                    "vol_up" -> "media.volume_up"
                    "vol_down" -> "media.volume_down"
                    else -> return
                }
                scope.launch { api.sendCommand(intent = intentName, targetDevice = "ubuntu_core") }
                return
            }
            runOnUiThread {
                when (action) {
                    "play_pause" -> media.playPause()
                    "next" -> media.next()
                    "prev" -> media.previous()
                    "stop" -> media.stop()
                    "vol_up" -> media.volumeUp()
                    "vol_down" -> media.volumeDown()
                }
            }
        }

        @JavascriptInterface
        fun reconnect(url: String) {
            api.baseUrl = url.ifBlank { "http://127.0.0.1:8000" }
            connectToCore()
        }

        @JavascriptInterface
        fun openUrl(url: String) {
            runOnUiThread {
                startActivity(Intent(Intent.ACTION_VIEW, android.net.Uri.parse(url)))
            }
        }

        @JavascriptInterface
        fun playNotificationSound() {
            runOnUiThread {
                runCatching {
                    val uri = android.media.RingtoneManager.getDefaultUri(android.media.RingtoneManager.TYPE_NOTIFICATION)
                    android.media.RingtoneManager.getRingtone(this@MainActivity, uri)?.play()
                }
            }
        }

        @JavascriptInterface
        fun wakePc(mac: String) {
            scope.launch(Dispatchers.IO) {
                runCatching {
                    val macBytes = mac.split(":").map { it.toInt(16).toByte() }.toByteArray()
                    val packet = ByteArray(6 + 16 * macBytes.size)
                    for (i in 0 until 6) packet[i] = 0xFF.toByte()
                    for (i in 6 until packet.size step macBytes.size) {
                        System.arraycopy(macBytes, 0, packet, i, macBytes.size)
                    }
                    java.net.DatagramSocket().use { sock ->
                        sock.broadcast = true
                        for (ip in listOf("192.168.29.255", "255.255.255.255")) {
                            val addr = java.net.InetAddress.getByName(ip)
                            sock.send(java.net.DatagramPacket(packet, packet.size, addr, 9))
                        }
                    }
                }
            }
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        media = BluetoothMediaController(this)

        webView = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            addJavascriptInterface(NovaBridge(), "NovaBridge")
            webViewClient = object : WebViewClient() {
                override fun onPageFinished(view: WebView?, url: String?) {
                    connectToCore()
                }
            }
            loadUrl("file:///android_asset/nova_console.html")
        }
        setContentView(webView)
        enableImmersiveFullscreen()
        registerReceiver(wakeReceiver, IntentFilter(WakeWordService.ACTION_WAKE_WORD), RECEIVER_NOT_EXPORTED)
        val metaFilter = IntentFilter().apply {
            addAction("com.spotify.music.metadatachanged")
            addAction("com.android.music.metadatachanged")
            addAction("com.miui.player.metadatachanged")
        }
        registerReceiver(mediaMetaReceiver, metaFilter, RECEIVER_EXPORTED)
        if (checkSelfPermission(android.Manifest.permission.RECORD_AUDIO) == android.content.pm.PackageManager.PERMISSION_GRANTED) {
            startForegroundService(Intent(this, WakeWordService::class.java))
        } else {
            requestPermissions(arrayOf(android.Manifest.permission.RECORD_AUDIO), 1001)
        }
        startMediaSessionPoller()
    }

    private fun startMediaSessionPoller() {
        scope.launch {
            val bm = getSystemService(Context.BATTERY_SERVICE) as android.os.BatteryManager
            while (true) {
                val pct = bm.getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY)
                val charging = bm.isCharging
                webView.evaluateJavascript("window.onNovaBattery($pct, $charging)", null)
                runCatching {
                    val btAdapter = android.bluetooth.BluetoothAdapter.getDefaultAdapter()
                    val bonded = btAdapter?.bondedDevices.orEmpty()
                    var btText = ""
                    for (dev in bonded) {
                        val m = dev.javaClass.getMethod("getBatteryLevel")
                        val lvl = m.invoke(dev) as? Int ?: -1
                        if (lvl in 0..100) {
                            btText = "${dev.name}: $lvl%"
                            break
                        }
                    }
                    val btEsc = JSONObject.quote(btText)
                    webView.evaluateJavascript("window.onNovaBtBattery($btEsc)", null)
                }
                if (!isCoreOnline) connectToCore()
                api.fetchSystemStats()?.let { st ->
                    val stEsc = JSONObject.quote(st.toString())
                    webView.evaluateJavascript("window.onNovaSystemStats($stEsc)", null)
                }
                kotlinx.coroutines.delay(5000)
            }
        }
        val enabled = androidx.core.app.NotificationManagerCompat.getEnabledListenerPackages(this).contains(packageName)
        if (!enabled) {
            startActivity(Intent(android.provider.Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        }
        scope.launch {
            val mgr = getSystemService(Context.MEDIA_SESSION_SERVICE) as android.media.session.MediaSessionManager
            val comp = android.content.ComponentName(this@MainActivity, NovaNotificationListenerService::class.java)
            while (true) {
                runCatching {
                    val sessions = mgr.getActiveSessions(comp)
                    val active = sessions.firstOrNull {
                        it.playbackState?.state == android.media.session.PlaybackState.STATE_PLAYING &&
                            !it.metadata?.getString(android.media.MediaMetadata.METADATA_KEY_TITLE).isNullOrBlank()
                    } ?: sessions.firstOrNull {
                        !it.metadata?.getString(android.media.MediaMetadata.METADATA_KEY_TITLE).isNullOrBlank()
                    }
                    val meta = active?.metadata
                    val title = meta?.getString(android.media.MediaMetadata.METADATA_KEY_TITLE)
                    val artist = meta?.getString(android.media.MediaMetadata.METADATA_KEY_ARTIST) ?: ""
                    if (!title.isNullOrBlank()) {
                        val tEsc = JSONObject.quote(title)
                        val aEsc = JSONObject.quote(artist)
                        webView.evaluateJavascript("window.onNovaTrackUpdate($tEsc, $aEsc)", null)
                    }
                }
                kotlinx.coroutines.delay(3000)
            }
        }
    }

    private var isCoreOnline = false

    private fun connectToCore() {
        scope.launch {
            val ok = api.registerHub()
            isCoreOnline = ok
            webView.evaluateJavascript("window.onNovaConnection($ok)", null)
            api.connectWebSocket(
                onEvent = { event ->
                    val escaped = JSONObject.quote(event.toString())
                    runOnUiThread {
                        webView.evaluateJavascript("window.onNovaEvent($escaped)", null)
                    }
                },
                onStateChange = { online ->
                    isCoreOnline = online
                    runOnUiThread {
                        webView.evaluateJavascript("window.onNovaConnection($online)", null)
                    }
                }
            )
        }
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (hasFocus) enableImmersiveFullscreen()
    }

    @Suppress("DEPRECATION")
    private fun enableImmersiveFullscreen() {
        window.decorView.systemUiVisibility = (
            android.view.View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                or android.view.View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                or android.view.View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                or android.view.View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                or android.view.View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                or android.view.View.SYSTEM_UI_FLAG_FULLSCREEN
            )
    }

    override fun onDestroy() {
        super.onDestroy()
        unregisterReceiver(wakeReceiver)
        unregisterReceiver(mediaMetaReceiver)
        media.shutdown()
    }
}
