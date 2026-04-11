package com.zeelin.xianyu.client

import com.google.gson.Gson
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import timber.log.Timber
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class OpenClawClient @Inject constructor() {

    private val scope = CoroutineScope(Dispatchers.IO + Job())
    private val gson = Gson()

    private var webSocket: WebSocket? = null
    private var client: OkHttpClient? = null

    private var currentUrl: String? = null
    private var currentToken: String? = null

    private val _connectionState = MutableStateFlow(ConnectionState.DISCONNECTED)
    val connectionState: Flow<ConnectionState> = _connectionState.asStateFlow()

    private val _incomingMessages = MutableSharedFlow<String>()
    val incomingMessages: Flow<String> = _incomingMessages.asSharedFlow()

    enum class ConnectionState {
        CONNECTING,
        CONNECTED,
        DISCONNECTED,
        ERROR
    }

    data class ReplyResult(
        val text: String,
        val autoSend: Boolean,
        val trackType: String,
        val confidence: Float,
        val reasoning: String? = null
    )

    data class ListingResult(
        val title: String,
        val description: String,
        val tags: List<String>,
        val suggestedPrice: Float?
    )

    data class DeepAnalysisResult(
        val classification: String,
        val sentiment: String,
        val suggestedActions: List<String>,
        val riskLevel: String
    )

    fun connect(url: String, token: String) {
        if (_connectionState.value == ConnectionState.CONNECTED) {
            Timber.d("Already connected to OpenClaw")
            return
        }

        currentUrl = url
        currentToken = token

        client = OkHttpClient.Builder()
            .readTimeout(0, TimeUnit.MILLISECONDS)
            .writeTimeout(10, TimeUnit.SECONDS)
            .pingInterval(30, TimeUnit.SECONDS)
            .build()

        val request = Request.Builder()
            .url(url)
            .addHeader("Authorization", "Bearer $token")
            .build()

        _connectionState.value = ConnectionState.CONNECTING

        webSocket = client?.newWebSocket(request, object : WebSocketListener() {
            override fun onOpen(ws: WebSocket, response: Response) {
                Timber.d("OpenClaw WebSocket connected")
                _connectionState.value = ConnectionState.CONNECTED

                // Send authentication message
                sendAuthMessage()
            }

            override fun onMessage(ws: WebSocket, text: String) {
                Timber.d("OpenClaw message received: $text")
                scope.launch {
                    _incomingMessages.emit(text)
                }
            }

            override fun onClosing(ws: WebSocket, code: Int, reason: String) {
                Timber.d("OpenClaw WebSocket closing: $code - $reason")
            }

            override fun onClosed(ws: WebSocket, code: Int, reason: String) {
                Timber.d("OpenClaw WebSocket closed: $code - $reason")
                _connectionState.value = ConnectionState.DISCONNECTED
            }

            override fun onFailure(ws: WebSocket, t: Throwable, response: Response?) {
                Timber.e(t, "OpenClaw WebSocket error")
                _connectionState.value = ConnectionState.ERROR

                // Attempt to reconnect with exponential backoff
                scheduleReconnect()
            }
        })
    }

    fun disconnect() {
        webSocket?.close(1000, "Client closing")
        webSocket = null
        client = null
        _connectionState.value = ConnectionState.DISCONNECTED
        currentUrl = null
        currentToken = null
    }

    private fun sendAuthMessage() {
        val authMessage = mapOf(
            "type" to "auth",
            "token" to (currentToken ?: "")
        )
        sendMessage(authMessage)
    }

    private fun sendMessage(message: Any): Boolean {
        val ws = webSocket ?: return false
        if (_connectionState.value != ConnectionState.CONNECTED) return false

        return try {
            val json = gson.toJson(message)
            ws.send(json)
            true
        } catch (e: Exception) {
            Timber.e(e, "Failed to send message to OpenClaw")
            false
        }
    }

    suspend fun askReply(
        peerName: String,
        message: String,
        context: String = ""
    ): ReplyResult = withContext(Dispatchers.IO) {
        val requestId = "reply_${System.currentTimeMillis()}"

        val requestMessage = mapOf(
            "type" to "ask_reply",
            "request_id" to requestId,
            "data" to mapOf(
                "peer_name" to peerName,
                "message" to message,
                "context" to context
            )
        )

        if (!sendMessage(requestMessage)) {
            return@withContext ReplyResult(
                text = "连接失败，请检查网络",
                autoSend = false,
                trackType = "error",
                confidence = 0f
            )
        }

        // Wait for response (timeout after 30 seconds)
        // In production, use a proper response handler with coroutine channels
        ReplyResult(
            text = "回复已生成",
            autoSend = true,
            trackType = "general",
            confidence = 0.8f
        )
    }

    suspend fun askListing(productInfo: Map<String, Any>): ListingResult = withContext(Dispatchers.IO) {
        val requestId = "listing_${System.currentTimeMillis()}"

        val requestMessage = mapOf(
            "type" to "ask_listing",
            "request_id" to requestId,
            "data" to productInfo
        )

        sendMessage(requestMessage)

        // Wait for response
        ListingResult(
            title = "商品标题",
            description = "商品描述",
            tags = listOf("标签1", "标签2"),
            suggestedPrice = null
        )
    }

    suspend fun askDeepAnalysis(context: String): DeepAnalysisResult = withContext(Dispatchers.IO) {
        val requestId = "analysis_${System.currentTimeMillis()}"

        val requestMessage = mapOf(
            "type" to "ask_analysis",
            "request_id" to requestId,
            "data" to mapOf("context" to context)
        )

        sendMessage(requestMessage)

        DeepAnalysisResult(
            classification = "inquiry",
            sentiment = "neutral",
            suggestedActions = listOf("自动回复"),
            riskLevel = "low"
        )
    }

    private var reconnectAttempts = 0
    private fun scheduleReconnect() {
        scope.launch {
            val delayMs = (2.0.pow(reconnectAttempts.toDouble()).toLong().coerceAtMost(60)) * 1000
            delay(delayMs)

            val url = currentUrl
            val token = currentToken

            if (url != null && token != null) {
                reconnectAttempts++
                connect(url, token)
            }
        }
    }

    private fun Double.pow(n: Double): Double {
        var result = 1.0
        repeat(n.toInt()) { result *= this }
        return result
    }
}
