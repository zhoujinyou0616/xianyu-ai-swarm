package com.zeelin.xianyu.data.repository

import android.net.Uri
import android.os.Build
import com.google.gson.Gson
import com.zeelin.xianyu.BuildConfig
import com.zeelin.xianyu.client.BridgeClient
import com.zeelin.xianyu.client.ClaimMobilePairingRequest
import com.zeelin.xianyu.client.LlmSettingsResponse
import com.zeelin.xianyu.client.MobilePairingPayload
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
import com.zeelin.xianyu.data.preferences.AiPreferences
import com.zeelin.xianyu.data.preferences.AiUserProfile
import com.zeelin.xianyu.data.preferences.CompanionConfig
import com.zeelin.xianyu.data.preferences.CompanionPreferencesRepository
import com.zeelin.xianyu.data.preferences.CustomModelPreset
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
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
            val payload = parsePairingPayload(rawPayload)
            validateMobileBridgeUrl(payload.base_url)
            bridgeClient.initialize(payload.base_url, "")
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

            preferencesRepository.savePairing(
                bridgeUrl = result.config.bridge_url,
                accessToken = result.config.access_token,
                deviceId = result.device.id,
                deviceName = result.device.device_name,
            )
            CompanionConfig(
                bridgeUrl = result.config.bridge_url,
                accessToken = result.config.access_token,
                deviceId = result.device.id,
                deviceName = result.device.device_name,
                pairedAt = System.currentTimeMillis(),
            )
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
        bridgeClient.initialize(config.bridgeUrl, config.accessToken)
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

    suspend fun getHealth(): Result<String> = withConfig {
        bridgeClient.getHealth().map { it.status }
    }

    private suspend fun <T> withConfig(block: suspend () -> Result<T>): Result<T> {
        val config = preferencesRepository.config.first()
        if (!config.isPaired) {
            return Result.failure(IllegalStateException("设备尚未绑定后台"))
        }
        bridgeClient.initialize(config.bridgeUrl, config.accessToken)
        return block()
    }

    private fun parsePairingPayload(rawPayload: String): MobilePairingPayload {
        return try {
            gson.fromJson(rawPayload, MobilePairingPayload::class.java)
        } catch (_: Exception) {
            val uri = Uri.parse(rawPayload)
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
            )
        }
    }

    private fun validateMobileBridgeUrl(baseUrl: String) {
        val host = Uri.parse(baseUrl).host?.lowercase().orEmpty()
        if (host == "127.0.0.1" || host == "localhost" || host == "0.0.0.0") {
            throw IllegalArgumentException("二维码中的后台地址不是手机可访问的局域网地址，请在后台重新生成二维码后再扫码")
        }
    }
}

private fun <T, R> Result<T>.map(transform: (T) -> R): Result<R> {
    return fold(
        onSuccess = { Result.success(transform(it)) },
        onFailure = { Result.failure(it) },
    )
}
