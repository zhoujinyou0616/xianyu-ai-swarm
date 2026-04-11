package com.zeelin.xianyu.service

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.app.Notification
import android.content.Intent
import android.os.Bundle
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import com.zeelin.xianyu.client.OpenClawClient
import com.zeelin.xianyu.data.model.Message
import com.zeelin.xianyu.data.repository.MessageRepository
import com.zeelin.xianyu.util.XianyuUIParser
import dagger.hilt.android.AndroidEntryPoint
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import timber.log.Timber
import java.util.Random
import javax.inject.Inject

@AndroidEntryPoint
class XianyuAccessibilityService : AccessibilityService() {

    companion object {
        const val XIANYU_PACKAGE = "com.taobao.idlefish"
        const val ACTION_REPLY_COMPLETED = "com.zeelin.xianyu.REPLY_COMPLETED"
        const val EXTRA_MESSAGE_ID = "message_id"
        const val EXTRA_SUCCESS = "success"

        var isRunning = false
            private set
    }

    @Inject
    lateinit var openClawClient: OpenClawClient

    @Inject
    lateinit var messageRepository: MessageRepository

    private val serviceScope = CoroutineScope(Dispatchers.Main + Job())
    private val random = Random()

    override fun onServiceConnected() {
        super.onServiceConnected()
        isRunning = true
        Timber.d("XianyuAccessibilityService connected")
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent) {
        if (event.packageName != XIANYU_PACKAGE) return

        when (event.eventType) {
            AccessibilityEvent.TYPE_NOTIFICATION_STATE_CHANGED -> {
                handleNotification(event)
            }
            AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED,
            AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED -> {
                handleScreenChange(event)
            }
        }
    }

    private fun handleNotification(event: AccessibilityEvent) {
        val notification = event.parcelableData as? Notification ?: return

        val extras = notification.extras
        val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString() ?: return
        val text = extras.getCharSequence(Notification.EXTRA_TEXT)?.toString() ?: return

        Timber.d("Received Xianyu notification - Title: $title, Text: $text")

        serviceScope.launch {
            try {
                val reply = openClawClient.askReply(
                    peerName = title,
                    message = text,
                    context = extractContext()
                )

                if (reply.autoSend) {
                    val success = performAutoReply(reply.text)
                    if (success) {
                        saveMessage(title, text, reply.text, true)
                    } else {
                        showConfirmationNotification(title, text, reply.text)
                    }
                } else {
                    showConfirmationNotification(title, text, reply.text)
                }
            } catch (e: Exception) {
                Timber.e(e, "Failed to process notification")
                showConfirmationNotification(title, text, null)
            }
        }
    }

    private fun handleScreenChange(event: AccessibilityEvent) {
        val rootNode = rootInActiveWindow ?: return

        when {
            XianyuUIParser.isChatScreen(rootNode) -> {
                Timber.d("Detected chat screen")
                // Could trigger message extraction here
            }
            XianyuUIParser.isProductDetailScreen(rootNode) -> {
                Timber.d("Detected product detail screen")
            }
            XianyuUIParser.isPublishScreen(rootNode) -> {
                Timber.d("Detected publish screen")
            }
        }
    }

    private suspend fun performAutoReply(replyText: String): Boolean {
        return try {
            // Human-like delay (1-3 seconds)
            val delayMs = 1000L + random.nextInt(2000)
            delay(delayMs)

            val rootNode = rootInActiveWindow ?: return false

            // Multi-strategy node finding
            val inputNode = XianyuUIParser.findInputBox(rootNode)
            val sendBtn = XianyuUIParser.findSendButton(rootNode)

            if (inputNode == null || sendBtn == null) {
                Timber.w("Could not find input box or send button")
                return false
            }

            // Fill in the text
            val args = Bundle()
            args.putCharSequence(
                AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,
                replyText
            )
            inputNode.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args)

            // Another human-like delay before clicking send
            delay(500L + random.nextInt(1000))

            // Click send button
            val success = sendBtn.performAction(AccessibilityNodeInfo.ACTION_CLICK)

            if (success) {
                Timber.d("Auto-reply sent successfully: $replyText")
            } else {
                Timber.w("Failed to click send button")
            }

            success
        } catch (e: Exception) {
            Timber.e(e, "Error performing auto reply")
            false
        }
    }

    private fun showConfirmationNotification(
        sender: String,
        message: String,
        replyText: String?
    ) {
        // Broadcast to app to show confirmation dialog
        val intent = Intent(ACTION_REPLY_COMPLETED).apply {
            putExtra("sender", sender)
            putExtra("message", message)
            putExtra("reply_text", replyText)
            putExtra(EXTRA_SUCCESS, false)
        }
        sendBroadcast(intent)
    }

    private fun saveMessage(
        sender: String,
        message: String,
        reply: String,
        autoSent: Boolean
    ) {
        serviceScope.launch(Dispatchers.IO) {
            try {
                val msg = Message(
                    id = generateMessageId(),
                    conversationId = sender,
                    sender = sender,
                    content = message,
                    reply = reply,
                    replyType = if (autoSent) "auto" else "manual",
                    timestamp = System.currentTimeMillis(),
                    processed = true
                )
                messageRepository.insertMessage(msg)

                // Broadcast completion
                val intent = Intent(ACTION_REPLY_COMPLETED).apply {
                    putExtra(EXTRA_MESSAGE_ID, msg.id)
                    putExtra(EXTRA_SUCCESS, true)
                }
                sendBroadcast(intent)
            } catch (e: Exception) {
                Timber.e(e, "Failed to save message")
            }
        }
    }

    private fun extractContext(): String {
        // Extract relevant context from the current screen
        val rootNode = rootInActiveWindow ?: return ""
        val chatUI = XianyuUIParser.parseChatScreen(rootNode)

        return buildString {
            chatUI.peerName?.text?.let { append("Peer: $it\n") }
            chatUI.productCard?.let { append("Has product card\n") }
        }
    }

    private fun generateMessageId(): String {
        return "msg_${System.currentTimeMillis()}_${random.nextInt(1000)}"
    }

    override fun onInterrupt() {
        Timber.d("XianyuAccessibilityService interrupted")
    }

    override fun onDestroy() {
        super.onDestroy()
        isRunning = false
        Timber.d("XianyuAccessibilityService destroyed")
    }
}
