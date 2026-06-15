package com.zeelin.xianyu.client

import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.PUT
import retrofit2.http.Query
import timber.log.Timber
import java.util.concurrent.TimeUnit
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class BridgeClient @Inject constructor() {

    private var apiService: BridgeApiService? = null
    private var baseUrl: String = ""
    private var authToken: String = ""
    private var transportMode: String = "direct"

    fun initialize(config: BridgeConnectionConfig) {
        baseUrl = normalizeBaseUrl(config.baseUrl)
        authToken = config.authToken
        transportMode = config.transportMode.ifBlank { "direct" }

        val loggingInterceptor = HttpLoggingInterceptor { message ->
            Timber.d("Bridge API: $message")
        }.apply {
            level = HttpLoggingInterceptor.Level.BASIC
        }

        val authInterceptor = Interceptor { chain ->
            val requestBuilder = chain.request().newBuilder()
            if (authToken.isNotBlank()) {
                requestBuilder.addHeader("Authorization", "Bearer $authToken")
            }
            chain.proceed(requestBuilder.build())
        }

        val clientBuilder = OkHttpClient.Builder()
            .addInterceptor(authInterceptor)
            .addInterceptor(loggingInterceptor)
            .connectTimeout(20, TimeUnit.SECONDS)
            .readTimeout(20, TimeUnit.SECONDS)
            .writeTimeout(20, TimeUnit.SECONDS)

        if (transportMode == "openziti") {
            val openzitiConfig = requireNotNull(config.openziti) {
                "OpenZiti transport requires an OpenZiti runtime configuration"
            }
            ZitiTransportManager.apply(clientBuilder, openzitiConfig)
        }

        val client = clientBuilder.build()

        apiService = Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(client)
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(BridgeApiService::class.java)
    }

    fun initialize(url: String, token: String = authToken) {
        initialize(
            BridgeConnectionConfig(
                baseUrl = url,
                authToken = token,
            ),
        )
    }

    fun configuredBaseUrl(): String = baseUrl

    fun configuredToken(): String = authToken

    fun configuredTransportMode(): String = transportMode

    suspend fun getHealth(): Result<HealthResponse> = runApi("health") {
        requireService().getHealth()
    }

    suspend fun getAccountsSummary(): Result<RemoteAccountsResponse> = runApi("accounts") {
        requireService().getAccounts()
    }

    suspend fun getMessages(
        accountId: String? = null,
        conversationId: String? = null,
        limit: Int = 50,
    ): Result<RemoteMessagesResponse> = runApi("messages") {
        requireService().getMessages(accountId, conversationId, limit)
    }

    suspend fun getConversations(accountId: String): Result<RemoteConversationsResponse> = runApi("conversations") {
        requireService().getConversations(accountId)
    }

    suspend fun sendMessage(request: SendMessageRequest): Result<Map<String, String>> = runApi("send message") {
        requireService().sendMessage(request)
    }

    suspend fun startAccount(accountId: String): Result<Map<String, String>> = runApi("start account") {
        requireService().startAccount(accountId)
    }

    suspend fun stopAccount(accountId: String): Result<Map<String, String>> = runApi("stop account") {
        requireService().stopAccount(accountId)
    }

    suspend fun getDailyStats(
        accountId: String? = null,
        date: String? = null,
    ): Result<RemoteDailyStats> = runApi("daily stats") {
        requireService().getDailyStats(accountId, date)
    }

    suspend fun getSummaryStats(accountId: String? = null): Result<RemoteSummaryStats> = runApi("summary stats") {
        requireService().getSummaryStats(accountId)
    }

    suspend fun getStrategy(accountId: String): Result<StrategyResponse> = runApi("strategy") {
        requireService().getStrategy(accountId)
    }

    suspend fun updateStrategy(request: StrategyUpdateRequest): Result<Map<String, String>> = runApi("update strategy") {
        requireService().updateStrategy(request)
    }

    suspend fun updateAccount(accountId: String, request: UpdateAccountRequest): Result<Map<String, String>> =
        runApi("update account") {
            requireService().updateAccount(accountId, request)
        }

    suspend fun getLlmSettings(): Result<LlmSettingsResponse> = runApi("llm settings") {
        requireService().getLlmSettings()
    }

    suspend fun updateLlmSettings(body: Map<String, String>): Result<Map<String, Any>> = runApi("update llm settings") {
        requireService().updateLlmSettings(body)
    }

    suspend fun getPrompts(): Result<PromptListResponse> = runApi("prompts") {
        requireService().getPrompts()
    }

    suspend fun updatePrompt(name: String, content: String): Result<Map<String, String>> = runApi("update prompt") {
        requireService().updatePrompt(name, mapOf("content" to content))
    }

    suspend fun claimMobilePairing(request: ClaimMobilePairingRequest): Result<ClaimMobilePairingResponse> =
        runApi("claim mobile pairing") {
            requireService().claimMobilePairing(request)
        }

    suspend fun revokeMobileDevice(deviceId: String): Result<Map<String, String>> = runApi("revoke mobile device") {
        requireService().revokeMobileDevice(deviceId)
    }

    suspend fun getRemoteAccountsCompat(): Result<List<com.zeelin.xianyu.data.model.Account>> {
        return getAccountsSummary().map { response ->
            response.accounts.map { remote ->
                com.zeelin.xianyu.data.model.Account(
                    id = remote.id,
                    name = remote.nickname ?: remote.xianyu_id ?: remote.id,
                    xianyuUserId = remote.xianyu_id ?: "",
                    xianyuUsername = remote.nickname ?: "",
                    isActive = remote.status == "active",
                    createdAt = System.currentTimeMillis(),
                    lastSyncTime = null,
                )
            }
        }
    }

    private fun normalizeBaseUrl(url: String): String {
        val trimmed = url.trim()
        return if (trimmed.endsWith("/")) trimmed else "$trimmed/"
    }

    private fun requireService(): BridgeApiService {
        checkNotNull(apiService) { "BridgeClient is not initialized" }
        return apiService!!
    }

    private suspend fun <T> runApi(label: String, block: suspend () -> T): Result<T> {
        return try {
            Result.success(block())
        } catch (e: Exception) {
            Timber.e(e, "BridgeClient $label failed")
            Result.failure(e)
        }
    }
}

private fun <T, R> Result<T>.map(transform: (T) -> R): Result<R> {
    return fold(
        onSuccess = { Result.success(transform(it)) },
        onFailure = { Result.failure(it) },
    )
}

interface BridgeApiService {

    @GET("health")
    suspend fun getHealth(): HealthResponse

    @GET("api/accounts")
    suspend fun getAccounts(): RemoteAccountsResponse

    @GET("api/messages")
    suspend fun getMessages(
        @Query("account_id") accountId: String? = null,
        @Query("conversation_id") conversationId: String? = null,
        @Query("limit") limit: Int = 50,
    ): RemoteMessagesResponse

    @POST("api/messages")
    suspend fun sendMessage(@Body request: SendMessageRequest): Map<String, String>

    @POST("api/accounts/{id}/start")
    suspend fun startAccount(@Path("id") accountId: String): Map<String, String>

    @POST("api/accounts/{id}/stop")
    suspend fun stopAccount(@Path("id") accountId: String): Map<String, String>

    @GET("api/conversations")
    suspend fun getConversations(@Query("account_id") accountId: String): RemoteConversationsResponse

    @GET("api/stats/daily")
    suspend fun getDailyStats(
        @Query("account_id") accountId: String? = null,
        @Query("date") date: String? = null,
    ): RemoteDailyStats

    @GET("api/stats/summary")
    suspend fun getSummaryStats(@Query("account_id") accountId: String? = null): RemoteSummaryStats

    @GET("api/settings/strategy")
    suspend fun getStrategy(@Query("account_id") accountId: String): StrategyResponse

    @POST("api/settings/strategy")
    suspend fun updateStrategy(@Body request: StrategyUpdateRequest): Map<String, String>

    @PUT("api/accounts/{id}")
    suspend fun updateAccount(
        @Path("id") accountId: String,
        @Body request: UpdateAccountRequest,
    ): Map<String, String>

    @GET("api/settings/llm")
    suspend fun getLlmSettings(): LlmSettingsResponse

    @POST("api/settings/llm")
    suspend fun updateLlmSettings(@Body body: Map<String, String>): Map<String, Any>

    @GET("api/prompts")
    suspend fun getPrompts(): PromptListResponse

    @PUT("api/prompts/{name}")
    suspend fun updatePrompt(
        @Path("name") name: String,
        @Body body: Map<String, String>,
    ): Map<String, String>

    @POST("api/mobile/pairing/claim")
    suspend fun claimMobilePairing(@Body request: ClaimMobilePairingRequest): ClaimMobilePairingResponse

    @DELETE("api/mobile/devices/{id}")
    suspend fun revokeMobileDevice(@Path("id") deviceId: String): Map<String, String>
}
