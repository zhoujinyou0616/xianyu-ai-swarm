package com.zeelin.xianyu.service

import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import dagger.hilt.android.AndroidEntryPoint
import timber.log.Timber
import javax.inject.Inject

@AndroidEntryPoint
class NotificationMonitorService : NotificationListenerService() {

    @Inject
    lateinit var autoReplyEngine: AutoReplyEngine

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        super.onNotificationPosted(sbn)

        if (sbn.packageName != XianyuAccessibilityService.XIANYU_PACKAGE) return

        val notification = sbn.notification ?: return
        val extras = notification.extras

        val title = extras.getCharSequence(android.app.Notification.EXTRA_TITLE)?.toString()
        val text = extras.getCharSequence(android.app.Notification.EXTRA_TEXT)?.toString()

        if (title != null && text != null) {
            Timber.d("NotificationMonitor: $title - $text")
            // Backup notification handling - can trigger AutoReplyEngine
            // This is used when AccessibilityService is not available
        }
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification) {
        super.onNotificationRemoved(sbn)
    }
}
