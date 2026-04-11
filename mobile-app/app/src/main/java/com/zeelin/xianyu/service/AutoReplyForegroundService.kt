package com.zeelin.xianyu.service

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import com.zeelin.xianyu.MainActivity
import com.zeelin.xianyu.R
import dagger.hilt.android.AndroidEntryPoint
import timber.log.Timber
import javax.inject.Inject

@AndroidEntryPoint
class AutoReplyForegroundService : Service() {

    @Inject
    lateinit var autoReplyEngine: AutoReplyEngine

    companion object {
        const val CHANNEL_ID = "xianyu_auto_reply_channel"
        const val NOTIFICATION_ID = 1001
        const val ACTION_START = "com.zeelin.xianyu.START_AUTO_REPLY"
        const val ACTION_STOP = "com.zeelin.xianyu.STOP_AUTO_REPLY"
    }

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        autoReplyEngine.startMonitoring()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> {
                autoReplyEngine.setAutoMode(true)
                startForeground(NOTIFICATION_ID, createNotification())
                Timber.d("AutoReplyForegroundService started")
            }
            ACTION_STOP -> {
                autoReplyEngine.setAutoMode(false)
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf()
                Timber.d("AutoReplyForegroundService stopped")
            }
        }
        return START_STICKY
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onDestroy() {
        super.onDestroy()
        autoReplyEngine.stopMonitoring()
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "闲鱼自动回复",
                NotificationManager.IMPORTANCE_LOW
            ).apply {
                description = "自动回复服务运行通知"
            }

            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }
    }

    private fun createNotification(): Notification {
        val intent = Intent(this, MainActivity::class.java)
        val pendingIntent = PendingIntent.getActivity(
            this,
            0,
            intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("闲鱼助手")
            .setContentText("自动回复服务运行中")
            .setSmallIcon(R.drawable.ic_launcher_foreground)
            .setContentIntent(pendingIntent)
            .setOngoing(true)
            .build()
    }
}
