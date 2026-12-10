package com.nova.hub.network

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class NovaApiClient(
    var baseUrl: String = "http://192.168.29.103:8000",
    var token: String = "nova-dev-bootstrap-token"
) {
    private val client = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .build()

    private val jsonType = "application/json; charset=utf-8".toMediaType()
    private var webSocket: WebSocket? = null

    suspend fun registerHub(): Boolean = withContext(Dispatchers.IO) {
        val body = JSONObject().apply {
            put("device_id", "redmi_hub")
            put("name", "Redmi 8A Dual")
            put("device_type", "hub")
            put("capabilities", JSONArray(listOf("media.play", "media.pause", "tts", "display.approvals", "display.notifications")))
        }
        val req = Request.Builder()
            .url("$baseUrl/devices/register")
            .addHeader("Authorization", "Bearer $token")
            .post(body.toString().toRequestBody(jsonType))
            .build()
        runCatching {
            client.newCall(req).execute().use { resp ->
                resp.isSuccessful
            }
        }.getOrDefault(false)
    }

    suspend fun sendCommand(
        intent: String? = null,
        rawText: String? = null,
        confirmed: Boolean = false,
        targetDevice: String? = null
    ): JSONObject? = withContext(Dispatchers.IO) {
        val body = JSONObject().apply {
            put("source_device", "redmi_hub")
            if (intent != null) put("intent", intent)
            if (rawText != null) put("raw_text", rawText)
            if (targetDevice != null) put("target_device", targetDevice)
            put("confirmed", confirmed)
        }
        val req = Request.Builder()
            .url("$baseUrl/commands")
            .addHeader("Authorization", "Bearer $token")
            .post(body.toString().toRequestBody(jsonType))
            .build()
        runCatching {
            client.newCall(req).execute().use { resp ->
                if (resp.isSuccessful) JSONObject(resp.body?.string() ?: "{}") else null
            }
        }.getOrNull()
    }

    suspend fun respondApproval(approvalId: String, approved: Boolean): Boolean = withContext(Dispatchers.IO) {
        val body = JSONObject().apply { put("approved", approved) }
        val req = Request.Builder()
            .url("$baseUrl/approvals/$approvalId/respond")
            .addHeader("Authorization", "Bearer $token")
            .post(body.toString().toRequestBody(jsonType))
            .build()
        runCatching { client.newCall(req).execute().use { it.isSuccessful } }.getOrDefault(false)
    }

    suspend fun fetchSystemStats(): JSONObject? = withContext(Dispatchers.IO) {
        val req = Request.Builder().url("$baseUrl/system/stats").get().build()
        runCatching {
            client.newCall(req).execute().use { resp ->
                if (resp.isSuccessful) JSONObject(resp.body?.string() ?: "{}") else null
            }
        }.getOrNull()
    }

    suspend fun fetchNotifications(): JSONArray = withContext(Dispatchers.IO) {
        val req = Request.Builder()
            .url("$baseUrl/notifications?limit=10")
            .addHeader("Authorization", "Bearer $token")
            .get()
            .build()
        runCatching {
            client.newCall(req).execute().use { resp ->
                if (resp.isSuccessful) JSONArray(resp.body?.string() ?: "[]") else JSONArray()
            }
        }.getOrDefault(JSONArray())
    }

    fun connectWebSocket(onEvent: (JSONObject) -> Unit, onStateChange: (Boolean) -> Unit) {
        webSocket?.close(1000, "Reconnecting")
        val wsUrl = baseUrl.replaceFirst("http", "ws") + "/ws/dashboard"
        val req = Request.Builder().url(wsUrl).build()
        webSocket = client.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: okhttp3.Response) {
                onStateChange(true)
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                runCatching { JSONObject(text) }.getOrNull()?.let(onEvent)
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                onStateChange(false)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: okhttp3.Response?) {
                onStateChange(false)
            }
        })
    }
}

