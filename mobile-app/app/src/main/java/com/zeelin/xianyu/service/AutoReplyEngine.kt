package com.zeelin.xianyu.service

import android.content.Context
import android.content.Intent
import com.zeelin.xianyu.client.OpenClawClient
import com.zeelin.xianyu.data.model.Message
import com.zeelin.xianyu.data.model.Strategy
import com.zeelin.xianyu.data.repository.MessageRepository
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import timber.log.Timber
import java.util.Random
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AutoReplyEngine @Inject constructor(
    @ApplicationContext private val context: Context,
    private val openClawClient: OpenClawClient,
    private val messageRepository: MessageRepository
) {

    private val scope = CoroutineScope(Dispatchers.IO + Job())
    private val random = Random()

    private val _isAutoModeEnabled = MutableStateFlow(false)
    val isAutoModeEnabled: Flow<Boolean> = _isAutoModeEnabled.asStateFlow()

    private val _currentStrategy = MutableStateFlow(Strategy.Type.MILD)
    val currentStrategy: Flow<Strategy.Type> = _currentStrategy.asStateFlow()

    private val _pendingConfirmations = MutableStateFlow<List<PendingReply>>(emptyList())
    val pendingConfirmations: Flow<List<PendingReply>> = _pendingConfirmations.asStateFlow()

    data class PendingReply(
        val messageId: String,
        val sender: String,
        val originalMessage: String,
        val suggestedReply: String,
        val timestamp: Long
    )

    fun setAutoMode(enabled: Boolean) {
        _isAutoModeEnabled.value = enabled
        Timber.d("Auto mode ${if (enabled) "enabled" else "disabled"}")
    }

    fun setStrategy(strategy: Strategy.Type) {
        _currentStrategy.value = strategy
        Timber.d("Strategy changed to: $strategy")
    }

    fun processIncomingMessage(sender: String, message: String, context: String = "") {
        scope.launch {
            try {
                if (!_isAutoModeEnabled.value) {
                    // Add to pending confirmations
                    addPendingConfirmation(sender, message, "")
                    return@launch
                }

                val strategy = _currentStrategy.value
                val reply = openClawClient.askReply(
                    peerName = sender,
                    message = message,
                    context = context
                )

                // Apply strategy overrides
                val finalReply = applyStrategyOverrides(reply, strategy)

                if (finalReply.autoSend) {
                    // Broadcast to AccessibilityService to send
                    broadcastReplyRequest(sender, finalReply.text)
                } else {
                    addPendingConfirmation(sender, message, finalReply.text)
                }
            } catch (e: Exception) {
                Timber.e(e, "Failed to process message from $sender")
                addPendingConfirmation(sender, message, null)
            }
        }
    }

    fun confirmReply(messageId: String, customReply: String? = null) {
        scope.launch {
            try {
                val pending = _pendingConfirmations.value.find { it.messageId == messageId }
                if (pending != null) {
                    val replyText = customReply ?: pending.suggestedReply
                    broadcastReplyRequest(pending.sender, replyText)

                    // Remove from pending
                    _pendingConfirmations.value = _pendingConfirmations.value
                        .filter { it.messageId != messageId }
                }
            } catch (e: Exception) {
                Timber.e(e, "Failed to confirm reply")
            }
        }
    }

    fun rejectReply(messageId: String) {
        _pendingConfirmations.value = _pendingConfirmations.value
            .filter { it.messageId != messageId }
    }

    private suspend fun applyStrategyOverrides(
        reply: OpenClawClient.ReplyResult,
        strategy: Strategy.Type
    ): OpenClawClient.ReplyResult {
        return when (strategy) {
            Strategy.Type.MILD -> reply.copy(
                autoSend = reply.autoSend && reply.confidence > 0.7f
            )
            Strategy.Type.AGGRESSIVE -> reply.copy(
                autoSend = reply.autoSend && reply.confidence > 0.5f
            )
            Strategy.Type.EXPERT -> reply.copy(
                autoSend = reply.autoSend && reply.confidence > 0.9f
            )
        }
    }

    private fun addPendingConfirmation(sender: String, message: String, reply: String?) {
        val pending = PendingReply(
            messageId = "pending_${System.currentTimeMillis()}",
            sender = sender,
            originalMessage = message,
            suggestedReply = reply ?: "需要人工处理",
            timestamp = System.currentTimeMillis()
        )
        _pendingConfirmations.value = _pendingConfirmations.value + pending

        // Show notification
        showConfirmationNotification(pending)
    }

    private fun broadcastReplyRequest(sender: String, replyText: String) {
        val intent = Intent(XianyuAccessibilityService.ACTION_REPLY_COMPLETED).apply {
            putExtra("sender", sender)
            putExtra("reply_text", replyText)
            putExtra("auto_send", true)
        }
        context.sendBroadcast(intent)
    }

    private fun showConfirmationNotification(pending: PendingReply) {
        // TODO: Implement system notification to show in Companion App
        Timber.d("Pending confirmation: ${pending.sender} - ${pending.originalMessage}")
    }

    fun startMonitoring() {
        scope.launch {
            while (true) {
                delay(60000) // Check every minute
                // Health check logic
            }
        }
    }

    fun stopMonitoring() {
        // Cleanup if needed
    }
}
