package com.zeelin.xianyu.util

import android.app.Notification
import timber.log.Timber

object NotificationExtractor {

    data class ExtractedMessage(
        val sender: String,
        val content: String,
        val timestamp: Long,
        val productId: String? = null
    )

    fun extractFromNotification(notification: Notification): ExtractedMessage? {
        val extras = notification.extras

        val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()
        val text = extras.getCharSequence(Notification.EXTRA_TEXT)?.toString()
        val bigText = extras.getCharSequence(Notification.EXTRA_BIG_TEXT)?.toString()
        val timestamp = notification.`when` ?: System.currentTimeMillis()

        if (title == null) return null

        val content = bigText ?: text ?: ""

        // Try to extract product ID if present
        val productId = extractProductId(content)

        return ExtractedMessage(
            sender = title,
            content = content,
            timestamp = timestamp,
            productId = productId
        )
    }

    private fun extractProductId(text: String): String? {
        // Xianyu notifications may contain product IDs in various formats
        // This is a placeholder - actual implementation depends on notification format
        val productPattern = Regex("""商品[：:]\s*(\w+)""")
        val match = productPattern.find(text)
        return match?.groupValues?.get(1)
    }

    fun isXianyuNotification(packageName: String?): Boolean {
        return packageName == "com.taobao.idlefish"
    }

    fun shouldProcessNotification(extracted: ExtractedMessage): Boolean {
        // Filter out system messages or non-chat notifications
        val content = extracted.content.lowercase()

        val skipPatterns = listOf(
            "系统通知",
            "闲鱼",
            "交易",
            "物流"
        )

        return !skipPatterns.any { content.contains(it) }
    }
}
