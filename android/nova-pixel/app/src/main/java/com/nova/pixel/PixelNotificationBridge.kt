package com.nova.pixel

import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import kotlin.concurrent.thread

class PixelNotificationBridge : NotificationListenerService() {
    private val client = OkHttpClient()
    private val jsonType = "application/json; charset=utf-8".toMediaType()

    override fun onNotificationPosted(sbn: StatusBarNotification?) {
        val pkg = sbn?.packageName ?: return
        if (pkg == packageName || pkg == "android") return
        val extras = sbn.notification?.extras ?: return
        val title = extras.getCharSequence("android.title")?.toString() ?: return
        val body = extras.getCharSequence("android.text")?.toString() ?: ""
        val appName = pkg.substringAfterLast('.')

        thread(start = true) {
            val payload = JSONObject().apply {
                put("source_device", "pixel_10a")
                put("app_name", appName)
                put("title", title)
                put("body", body)
            }
            val req = Request.Builder()
                .url("http://192.168.29.103:8000/notifications")
                .addHeader("Authorization", "Bearer nova-dev-bootstrap-token")
                .post(payload.toString().toRequestBody(jsonType))
                .build()
            runCatching { client.newCall(req).execute().close() }
        }
    }
}

