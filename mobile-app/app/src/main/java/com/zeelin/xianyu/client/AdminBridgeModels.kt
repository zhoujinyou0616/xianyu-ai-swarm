package com.zeelin.xianyu.client

data class HealthResponse(
    val status: String,
    val version: String,
    val timestamp: String? = null,
)

data class RemoteAccountsResponse(
    val total: Int = 0,
    val accounts: List<RemoteAccount> = emptyList(),
)

data class RemoteAccount(
    val id: String,
    val xianyu_id: String? = null,
    val nickname: String? = null,
    val status: String = "unknown",
    val auto_mode: String = "auto",
    val negotiation_strategy: String? = null,
    val created_at: String? = null,
    val connected: Boolean = false,
    val last_error: String? = null,
)

data class RemoteConversationsResponse(
    val total: Int = 0,
    val conversations: List<RemoteConversation> = emptyList(),
)

data class RemoteConversation(
    val conversation_id: String,
    val peer_user_id: String,
    val peer_nickname: String? = null,
    val peer_display_name: String? = null,
    val account_nickname: String? = null,
    val last_message: String? = null,
    val last_message_at: String? = null,
    val message_count: Int = 0,
    val customer_segment: RemoteCustomerSegment? = null,
    val customer_level: String? = null,
    val customer_tags: List<String> = emptyList(),
    val purchase_count: Int = 0,
    val total_spent: Double = 0.0,
)

data class RemoteMessagesResponse(
    val total: Int = 0,
    val messages: List<RemoteMessage> = emptyList(),
)

data class RemoteMessage(
    val id: String,
    val account_id: String? = null,
    val account_nickname: String? = null,
    val conversation_id: String,
    val peer_user_id: String? = null,
    val peer_nickname: String? = null,
    val peer_display_name: String? = null,
    val direction: String,
    val content: String? = null,
    val sender_type: String? = null,
    val sender_display_name: String? = null,
    val intent: String? = null,
    val processing_track: String? = null,
    val item_id: String? = null,
    val customer_segment: RemoteCustomerSegment? = null,
    val customer_level: String? = null,
    val customer_tags: List<String> = emptyList(),
    val purchase_count: Int = 0,
    val total_spent: Double = 0.0,
    val created_at: String? = null,
)

data class RemoteCustomerSegment(
    val level: String? = null,
    val price_sensitivity: String? = null,
    val is_returning: Boolean = false,
    val system_tags: List<String> = emptyList(),
    val manual_tags: List<String> = emptyList(),
    val all_tags: List<String> = emptyList(),
    val purchase_count: Int = 0,
    val total_spent: Double = 0.0,
)

data class SendMessageRequest(
    val account_id: String,
    val conversation_id: String,
    val peer_user_id: String,
    val content: String,
)

data class RemoteDailyStats(
    val date: String? = null,
    val account_id: String? = null,
    val total_messages: Int = 0,
    val inbound_count: Int = 0,
    val outbound_ai_count: Int = 0,
    val outbound_manual_count: Int = 0,
    val reply_rate: Double = 0.0,
)

data class RemoteSummaryStats(
    val accounts: SummaryAccounts = SummaryAccounts(),
    val customers: SummaryCustomers = SummaryCustomers(),
    val messages: SummaryMessages = SummaryMessages(),
    val negotiations: SummaryNegotiations = SummaryNegotiations(),
)

data class SummaryAccounts(
    val total: Int = 0,
    val active: Int = 0,
)

data class SummaryCustomers(
    val total: Int = 0,
)

data class SummaryMessages(
    val last_7_days: Int = 0,
)

data class SummaryNegotiations(
    val active: Int = 0,
    val successful: Int = 0,
    val total: Int = 0,
)

data class StrategyResponse(
    val account_id: String,
    val auto_mode: String,
)

data class StrategyUpdateRequest(
    val account_id: String,
    val auto_mode: String,
)

data class UpdateAccountRequest(
    val nickname: String? = null,
)

data class LlmSettingsResponse(
    val llm_api_key: String = "",
    val llm_base_url: String = "",
    val llm_model_fast: String = "",
    val llm_model_deep: String = "",
    val llm_temperature: String = "",
)

data class PromptListResponse(
    val prompts: Map<String, String> = emptyMap(),
)

data class MobilePairingPayload(
    val type: String,
    val version: Int,
    val base_url: String,
    val session_id: String,
    val pairing_token: String,
    val expires_at: String? = null,
    val transport_mode: String? = null,
    val openziti: OpenZitiPairingPayload? = null,
)

data class OpenZitiPairingPayload(
    val service_name: String,
    val intercept_url: String,
    val intercept_host: String,
    val intercept_port: Int,
    val intercept_scheme: String = "http",
    val bootstrap_method: String,
    val identity_json_b64: String? = null,
    val enrollment_jwt: String? = null,
)

data class BridgeConnectionConfig(
    val baseUrl: String = "",
    val authToken: String = "",
    val transportMode: String = "direct",
    val openziti: OpenZitiRuntimeConfig? = null,
)

data class OpenZitiRuntimeConfig(
    val serviceName: String,
    val interceptUrl: String,
    val bootstrapMethod: String = "identity_json",
    val identityData: String,
    val identityFormat: String = "identity_json",
)

data class ClaimMobilePairingRequest(
    val session_id: String,
    val pairing_token: String,
    val device_name: String,
    val device_model: String,
    val device_brand: String,
    val app_version: String,
    val platform: String = "android",
)

data class ClaimMobilePairingResponse(
    val message: String,
    val device: MobileDeviceRegistration,
    val config: MobileDeviceConfig,
)

data class MobileDeviceRegistration(
    val id: String,
    val device_name: String,
    val device_model: String? = null,
    val app_version: String? = null,
    val platform: String? = null,
)

data class MobileDeviceConfig(
    val bridge_url: String,
    val access_token: String,
    val transport_mode: String? = null,
    val openziti: OpenZitiPairingPayload? = null,
)

typealias DailyStats = RemoteDailyStats
typealias SummaryStats = RemoteSummaryStats
