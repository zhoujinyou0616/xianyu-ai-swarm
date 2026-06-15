package com.zeelin.xianyu.data.repository

import android.net.Uri
import android.os.Build
import com.google.gson.Gson
import com.zeelin.xianyu.BuildConfig
import com.zeelin.xianyu.client.BridgeConnectionConfig
import com.zeelin.xianyu.client.BridgeClient
import com.zeelin.xianyu.client.ClaimMobilePairingRequest
import com.zeelin.xianyu.client.LlmSettingsResponse
import com.zeelin.xianyu.client.MobilePairingPayload
import com.zeelin.xianyu.client.OpenZitiPairingPayload
import com.zeelin.xianyu.client.OpenZitiRuntimeConfig
import com.zeelin.xianyu.client.PromptListResponse
import com.zeelin.xianyu.client.RemoteAccount
import com.zeelin.xianyu.client.RemoteConversation
import com.zeelin.xianyu.client.RemoteDailyStats
import com.zeelin.xianyu.client.RemoteMessage
import com.zeelin.xianyu.client.RemoteSummaryStats
import com.zeelin.xianyu.client.SendMessageRequest
import com.zeelin.xianyu.client.StrategyResponse
import com.zeelin.xianyu.client.StrategyUpdateRequest
import com.zeelin.xianyu.client.UpdateAccountRequest
import com.zeelin.xianyu.client.ZitiTransportManager
import com.zeelin.xianyu.data.preferences.AiPreferences
import com.zeelin.xianyu.data.preferences.AiUserProfile
import com.zeelin.xianyu.data.preferences.CompanionConfig
import com.zeelin.xianyu.data.preferences.CompanionPreferencesRepository
import com.zeelin.xianyu.data.preferences.CustomModelPreset
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withContext
import timber.log.Timber
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AdminRepository @Inject constructor(
    private val bridgeClient: BridgeClient,
    private val preferencesRepository: CompanionPreferencesRepository,
) {

    private val gson = Gson()

    val config: Flow<CompanionConfig> = preferencesRepository.config
    val aiPreferences: Flow<AiPreferences> = preferencesRepository.aiPreferences

    suspend fun pairWithPayload(rawPayload: String): Result<CompanionConfig> {
        return runCatching {
            Timber.i("Pairing: parsing QR payload")
            val payload = parsePairingPayload(rawPayload)
            Timber.i("Pairing: base_url=${payload.base_url} transport=${payload.transport_mode} openziti=${payload.openziti != null}")
            validateMobileBridgeUrl(payload.base_url)

            val pairingConnection = withContext(Dispatchers.IO) {
                Timber.i("Pairing: building connection config (IO)")
                buildConnectionConfig(
                    baseUrl = payload.base_url,
                    accessToken = "",
                    transportMode = payload.transport_mode,
                    openzitiPayload = payload.openziti,
                )
            }

            withContext(Dispatchers.IO) {
                Timber.i("Pairing: initializing bridge client (IO)")
                bridgeClient.initialize(pairingConnection)
            }

            Timber.i("Pairing: claiming mobile pairing")
            val result = bridgeClient.claimMobilePairing(
                ClaimMobilePairingRequest(
                    session_id = payload.session_id,
                    pairing_token = payload.pairing_token,
                    device_name = "${Build.MANUFACTURER} ${Build.MODEL}".trim(),
                    device_model = Build.MODEL ?: "Android",
                    device_brand = Build.BRAND ?: Build.MANUFACTURER ?: "Android",
                    app_version = BuildConfig.VERSION_NAME,
                ),
            ).getOrThrow()

            val persistedConnection = buildConnectionConfig(
                baseUrl = result.config.bridge_url,
                accessToken = result.config.access_token,
                transportMode = result.config.transport_mode ?: payload.transport_mode,
                openzitiPayload = result.config.openziti ?: payload.openziti,
                fallbackOpenZiti = pairingConnection.openziti,
            )

            preferencesRepository.savePairing(
                bridgeUrl = persistedConnection.baseUrl,
                accessToken = persistedConnection.authToken,
                deviceId = result.device.id,
                deviceName = result.device.device_name,
                transportMode = persistedConnection.transportMode,
                openZiti = persistedConnection.openziti,
            )
            Timber.i("Pairing: success, device=${result.device.id}")
            CompanionConfig(
                bridgeUrl = persistedConnection.baseUrl,
                accessToken = persistedConnection.authToken,
                deviceId = result.device.id,
                deviceName = result.device.device_name,
                pairedAt = System.currentTimeMillis(),
                transportMode = persistedConnection.transportMode,
                openZitiServiceName = persistedConnection.openziti?.serviceName.orEmpty(),
                openZitiInterceptUrl = persistedConnection.openziti?.interceptUrl.orEmpty(),
                openZitiBootstrapMethod = persistedConnection.openziti?.bootstrapMethod.orEmpty(),
                openZitiIdentityFormat = persistedConnection.openziti?.identityFormat.orEmpty(),
                openZitiIdentityJson = persistedConnection.openziti?.identityData.orEmpty(),
            )
        }.also { pairingResult ->
            if (pairingResult.isFailure) {
                Timber.e(pairingResult.exceptionOrNull() ?: RuntimeException("unknown"), "Pairing: failed")
            }
        }
    }

    suspend fun clearPairing() {
        preferencesRepository.clearPairing()
    }

    suspend fun revokeCurrentDevice(): Result<Unit> {
        val config = preferencesRepository.config.first()
        if (!config.isPaired || config.deviceId.isBlank()) {
            preferencesRepository.clearPairing()
            return Result.success(Unit)
        }
        bridgeClient.initialize(config.toConnectionConfig())
        val result = bridgeClient.revokeMobileDevice(config.deviceId).map { Unit }
        preferencesRepository.clearPairing()
        return result
    }

    suspend fun saveSelectedAccount(accountId: String) {
        preferencesRepository.saveSelectedAccount(accountId)
    }

    suspend fun saveAiUserProfile(profile: AiUserProfile) {
        preferencesRepository.saveAiUserProfile(profile)
    }

    suspend fun saveCustomModels(models: List<CustomModelPreset>) {
        preferencesRepository.saveCustomModels(models)
    }

    suspend fun getAccounts(): Result<List<RemoteAccount>> = withConfig {
        bridgeClient.getAccountsSummary().map { it.accounts }
    }

    suspend fun getConversations(accountId: String): Result<List<RemoteConversation>> = withConfig {
        bridgeClient.getConversations(accountId).map { it.conversations }
    }

    suspend fun getMessages(
        accountId: String,
        conversationId: String,
        limit: Int = 100,
    ): Result<List<RemoteMessage>> = withConfig {
        bridgeClient.getMessages(accountId = accountId, conversationId = conversationId, limit = limit)
            .map { response ->
                response.messages.sortedBy { it.created_at ?: "" }
            }
    }

    suspend fun sendMessage(
        accountId: String,
        conversationId: String,
        peerUserId: String,
        content: String,
    ): Result<Unit> = withConfig {
        bridgeClient.sendMessage(
            SendMessageRequest(
                account_id = accountId,
                conversation_id = conversationId,
                peer_user_id = peerUserId,
                content = content,
            ),
        ).map { Unit }
    }

    suspend fun startAccount(accountId: String): Result<Unit> = withConfig {
        bridgeClient.startAccount(accountId).map { Unit }
    }

    suspend fun stopAccount(accountId: String): Result<Unit> = withConfig {
        bridgeClient.stopAccount(accountId).map { Unit }
    }

    suspend fun getDailyStats(accountId: String? = null): Result<RemoteDailyStats> = withConfig {
        bridgeClient.getDailyStats(accountId)
    }

    suspend fun getSummary(accountId: String? = null): Result<RemoteSummaryStats> = withConfig {
        bridgeClient.getSummaryStats(accountId)
    }

    suspend fun getStrategy(accountId: String): Result<StrategyResponse> = withConfig {
        bridgeClient.getStrategy(accountId)
    }

    suspend fun updateStrategy(accountId: String, autoMode: String): Result<Unit> = withConfig {
        bridgeClient.updateStrategy(
            StrategyUpdateRequest(
                account_id = accountId,
                auto_mode = autoMode,
            ),
        ).map { Unit }
    }

    suspend fun updateAccountNickname(accountId: String, nickname: String): Result<Unit> = withConfig {
        bridgeClient.updateAccount(
            accountId = accountId,
            request = UpdateAccountRequest(nickname = nickname),
        ).map { Unit }
    }

    suspend fun getLlmSettings(): Result<LlmSettingsResponse> = withConfig {
        bridgeClient.getLlmSettings()
    }

    suspend fun updateLlmSettings(
        baseUrl: String,
        apiKey: String,
        fastModel: String,
        deepModel: String,
    ): Result<Unit> = withConfig {
        bridgeClient.updateLlmSettings(
            mapOf(
                "llm_base_url" to baseUrl,
                "llm_api_key" to apiKey,
                "llm_model_fast" to fastModel,
                "llm_model_deep" to deepModel,
            ),
        ).map { Unit }
    }

    suspend fun getPrompts(): Result<PromptListResponse> = withConfig {
        bridgeClient.getPrompts()
    }

    suspend fun updatePrompt(name: String, content: String): Result<Unit> = withConfig {
        bridgeClient.updatePrompt(name, content).map { Unit }
    }

    suspend fun getHealth(): Result<String> = withConfig {
        bridgeClient.getHealth().map { it.status }
    }

    private suspend fun <T> withConfig(block: suspend () -> Result<T>): Result<T> {
        val config = preferencesRepository.config.first()
        if (!config.isPaired) {
            return Result.failure(IllegalStateException("设备尚未绑定后台"))
        }
        bridgeClient.initialize(config.toConnectionConfig())
        return block()
    }

    private fun parsePairingPayload(rawPayload: String): MobilePairingPayload {
        return try {
            gson.fromJson(rawPayload, MobilePairingPayload::class.java)
        } catch (_: Exception) {
            val uri = Uri.parse(rawPayload)
            val transportMode = uri.getQueryParameter("transport_mode")
            val openzitiPayload = if (transportMode == "openziti") {
                val interceptUrl = uri.getQueryParameter("openziti_intercept_url").orEmpty()
                val serviceName = uri.getQueryParameter("openziti_service_name").orEmpty()
                if (interceptUrl.isNotBlank() && serviceName.isNotBlank()) {
                    OpenZitiPairingPayload(
                        service_name = serviceName,
                        intercept_url = interceptUrl,
                        intercept_host = uri.getQueryParameter("openziti_intercept_host").orEmpty(),
                        intercept_port = uri.getQueryParameter("openziti_intercept_port")?.toIntOrNull() ?: 13000,
                        intercept_scheme = uri.getQueryParameter("openziti_intercept_scheme") ?: "http",
                        bootstrap_method = uri.getQueryParameter("openziti_bootstrap_method")
                            ?: if (!uri.getQueryParameter("openziti_enrollment_jwt").isNullOrBlank()) "enrollment_jwt" else "identity_json",
                        identity_json_b64 = uri.getQueryParameter("openziti_identity_json_b64"),
                        enrollment_jwt = uri.getQueryParameter("openziti_enrollment_jwt"),
                    )
                } else {
                    null
                }
            } else {
                null
            }
            MobilePairingPayload(
                type = uri.getQueryParameter("type") ?: "xianyu_bridge_mobile_pairing",
                version = uri.getQueryParameter("version")?.toIntOrNull() ?: 1,
                base_url = uri.getQueryParameter("base_url")
                    ?: throw IllegalArgumentException("二维码缺少后台地址"),
                session_id = uri.getQueryParameter("session_id")
                    ?: throw IllegalArgumentException("二维码缺少会话标识"),
                pairing_token = uri.getQueryParameter("pairing_token")
                    ?: throw IllegalArgumentException("二维码缺少配对令牌"),
                expires_at = uri.getQueryParameter("expires_at"),
                transport_mode = transportMode,
                openziti = openzitiPayload,
            )
        }
    }

    private fun validateMobileBridgeUrl(baseUrl: String) {
        val host = Uri.parse(baseUrl).host?.lowercase().orEmpty()
        if (host == "127.0.0.1" || host == "localhost" || host == "0.0.0.0") {
            throw IllegalArgumentException("二维码中的后台地址不是手机可访问的局域网地址，请在后台重新生成二维码后再扫码")
        }
    }
    private fun CompanionConfig.toConnectionConfig(): BridgeConnectionConfig {
        val openZitiRuntime = if (transportMode == "openziti" && openZitiIdentityJson.isNotBlank()) {
            OpenZitiRuntimeConfig(
                serviceName = openZitiServiceName,
                interceptUrl = openZitiInterceptUrl.ifBlank { bridgeUrl },
                bootstrapMethod = openZitiBootstrapMethod.ifBlank { "identity_json" },
                identityData = openZitiIdentityJson,
                identityFormat = openZitiIdentityFormat.ifBlank { "identity_json" },
            )
        } else {
            null
        }

        return BridgeConnectionConfig(
            baseUrl = bridgeUrl,
            authToken = accessToken,
            transportMode = transportMode.ifBlank { "direct" },
            openziti = openZitiRuntime,
        )
    }

    private fun buildConnectionConfig(
        baseUrl: String,
        accessToken: String,
        transportMode: String?,
        openzitiPayload: OpenZitiPairingPayload?,
        fallbackOpenZiti: OpenZitiRuntimeConfig? = null,
    ): BridgeConnectionConfig {
        val resolvedTransportMode = transportMode?.ifBlank { null }
            ?: if (openzitiPayload != null || fallbackOpenZiti != null) "openziti" else "direct"

        val openZitiRuntime = if (resolvedTransportMode == "openziti") {
            when {
                fallbackOpenZiti != null && (
                    openzitiPayload == null
                        || (
                            fallbackOpenZiti.serviceName == openzitiPayload.service_name
                                && fallbackOpenZiti.interceptUrl == openzitiPayload.intercept_url
                        )
                    ) -> fallbackOpenZiti

                openzitiPayload != null -> ZitiTransportManager.resolveRuntimeConfig(openzitiPayload)
                fallbackOpenZiti != null -> fallbackOpenZiti
                else -> throw IllegalArgumentException("OpenZiti pairing payload is missing runtime bootstrap data")
            }
        } else {
            null
        }

        return BridgeConnectionConfig(
            baseUrl = baseUrl,
            authToken = accessToken,
            transportMode = resolvedTransportMode,
            openziti = openZitiRuntime,
        )
    }
}

private fun <T, R> Result<T>.map(transform: (T) -> R): Result<R> {
    return fold(
        onSuccess = { Result.success(transform(it)) },
        onFailure = { Result.failure(it) },
    )
}
