package com.nova.hub.voice

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import android.os.IBinder
import androidx.core.app.NotificationCompat
import org.vosk.Model
import org.vosk.Recognizer
import java.io.File
import kotlin.concurrent.thread

class WakeWordService : Service() {
    @Volatile
    private var running = false
    private var audioRecord: AudioRecord? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startForeground(101, createNotification())
        if (!running) {
            running = true
            thread(start = true) { listenLoop() }
        }
        return START_STICKY
    }

    private fun listenLoop() {
        val modelDir = File(getExternalFilesDir(null), "vosk-model")
        if (!modelDir.exists()) {
            stopSelf()
            return
        }

        val sampleRate = 16000
        val bufferSize = AudioRecord.getMinBufferSize(
            sampleRate, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT
        ).coerceAtLeast(4096)

        val model = Model(modelDir.absolutePath)
        val recognizer = Recognizer(model, sampleRate.toFloat(), "[\"hey nova\", \"[unk]\"]")
        val record = AudioRecord(
            MediaRecorder.AudioSource.VOICE_RECOGNITION,
            sampleRate,
            AudioFormat.CHANNEL_IN_MONO,
            AudioFormat.ENCODING_PCM_16BIT,
            bufferSize
        )
        audioRecord = record
        record.startRecording()

        val buffer = ShortArray(bufferSize / 2)
        while (running) {
            val read = record.read(buffer, 0, buffer.size)
            if (read > 0 && recognizer.acceptWaveForm(buffer, read)) {
                val res = recognizer.result.lowercase()
                if (res.contains("hey nova")) {
                    sendBroadcast(Intent(ACTION_WAKE_WORD))
                }
            }
        }

        record.stop()
        record.release()
        recognizer.close()
        model.close()
    }

    private fun createNotification(): Notification {
        val channelId = "nova_wake_word"
        val mgr = getSystemService(NotificationManager::class.java)
        val channel = NotificationChannel(
            channelId, "NOVA Wake Word", NotificationManager.IMPORTANCE_LOW
        )
        mgr.createNotificationChannel(channel)
        return NotificationCompat.Builder(this, channelId)
            .setContentTitle("NOVA Hub")
            .setContentText("Listening for \"Hey Nova\"")
            .setSmallIcon(android.R.drawable.ic_btn_speak_now)
            .setOngoing(true)
            .build()
    }

    override fun onDestroy() {
        running = false
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    companion object {
        const val ACTION_WAKE_WORD = "com.nova.hub.WAKE_WORD_DETECTED"
    }
}

