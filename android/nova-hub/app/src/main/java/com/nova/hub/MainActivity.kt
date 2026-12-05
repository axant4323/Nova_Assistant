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
        fun mediaAction(action: String) {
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
                    val meta = sessions.firstOrNull()?.metadata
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

    private fun connectToCore() {
        scope.launch {
            val ok = api.registerHub()
            webView.evaluateJavascript("window.onNovaConnection($ok)", null)
            api.connectWebSocket(
                onEvent = { event ->
                    val escaped = JSONObject.quote(event.toString())
                    runOnUiThread {
                        webView.evaluateJavascript("window.onNovaEvent($escaped)", null)
                    }
                },
                onStateChange = { online ->
                    runOnUiThread {
                        webView.evaluateJavascript("window.onNovaConnection($online)", null)
                    }
                }
            )
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        unregisterReceiver(wakeReceiver)
        unregisterReceiver(mediaMetaReceiver)
        media.shutdown()
    }
}
