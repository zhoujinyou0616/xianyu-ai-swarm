package com.zeelin.xianyu.data.preferences

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import com.zeelin.xianyu.client.OpenZitiRuntimeConfig
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import javax.inject.Inject
import javax.inject.Singleton

private val Context.dataStore by preferencesDataStore(name = "xianyu_companion_preferences")

data class CompanionConfig(
    val bridgeUrl: String = "",
    val accessToken: String = "",
    val deviceId: String = "",
    val deviceName: String = "",
    val selectedAccountId: String = "",
    val pairedAt: Long = 0L,
    val transportMode: String = "direct",
    val openZitiServiceName: String = "",
    val openZitiInterceptUrl: String = "",
    val openZitiBootstrapMethod: String = "",
    val openZitiIdentityFormat: String = "",
    val openZitiIdentityJson: String = "",
) {
    val isPaired: Boolean
        get() = bridgeUrl.isNotBlank() && accessToken.isNotBlank()
}

data class AiUserProfile(
    val operatorName: String = "",
    val teamName: String = "",
    val notes: String = "",
)

data class CustomModelPreset(
    val providerKey: String = "custom",
    val providerName: String = "",
    val modelName: String = "",
    val baseUrl: String = "",
) {
    val stableId: String
        get() = listOf(providerKey, providerName, modelName, baseUrl).joinToString("|")
}

data class AiPreferences(
    val userProfile: AiUserProfile = AiUserProfile(),
    val customModels: List<CustomModelPreset> = emptyList(),
)

@Singleton
class CompanionPreferencesRepository @Inject constructor(
    @ApplicationContext private val context: Context,
) {

    private val gson = Gson()
    private val customModelListType = object : TypeToken<List<CustomModelPreset>>() {}.type

    val config: Flow<CompanionConfig> = context.dataStore.data.map { prefs ->
        CompanionConfig(
            bridgeUrl = prefs[Keys.BRIDGE_URL].orEmpty(),
            accessToken = prefs[Keys.ACCESS_TOKEN].orEmpty(),
            deviceId = prefs[Keys.DEVICE_ID].orEmpty(),
            deviceName = prefs[Keys.DEVICE_NAME].orEmpty(),
            selectedAccountId = prefs[Keys.SELECTED_ACCOUNT_ID].orEmpty(),
            pairedAt = prefs[Keys.PAIRED_AT] ?: 0L,
            transportMode = prefs[Keys.TRANSPORT_MODE].orEmpty().ifBlank { "direct" },
            openZitiServiceName = prefs[Keys.OPENZITI_SERVICE_NAME].orEmpty(),
            openZitiInterceptUrl = prefs[Keys.OPENZITI_INTERCEPT_URL].orEmpty(),
            openZitiBootstrapMethod = prefs[Keys.OPENZITI_BOOTSTRAP_METHOD].orEmpty(),
            openZitiIdentityFormat = prefs[Keys.OPENZITI_IDENTITY_FORMAT].orEmpty(),
            openZitiIdentityJson = prefs[Keys.OPENZITI_IDENTITY_JSON].orEmpty(),
        )
    }

    val aiPreferences: Flow<AiPreferences> = context.dataStore.data.map { prefs ->
        AiPreferences(
            userProfile = AiUserProfile(
                operatorName = prefs[Keys.AI_OPERATOR_NAME].orEmpty(),
                teamName = prefs[Keys.AI_TEAM_NAME].orEmpty(),
                notes = prefs[Keys.AI_USER_NOTES].orEmpty(),
            ),
            customModels = parseCustomModels(prefs[Keys.AI_CUSTOM_MODELS]),
        )
    }

    suspend fun savePairing(
        bridgeUrl: String,
        accessToken: String,
        deviceId: String,
        deviceName: String,
        transportMode: String = "direct",
        openZiti: OpenZitiRuntimeConfig? = null,
    ) {
        context.dataStore.edit { prefs ->
            prefs[Keys.BRIDGE_URL] = bridgeUrl
            prefs[Keys.ACCESS_TOKEN] = accessToken
            prefs[Keys.DEVICE_ID] = deviceId
            prefs[Keys.DEVICE_NAME] = deviceName
            prefs[Keys.PAIRED_AT] = System.currentTimeMillis()
            prefs[Keys.TRANSPORT_MODE] = transportMode
            if (openZiti != null) {
                prefs[Keys.OPENZITI_SERVICE_NAME] = openZiti.serviceName
                prefs[Keys.OPENZITI_INTERCEPT_URL] = openZiti.interceptUrl
                prefs[Keys.OPENZITI_BOOTSTRAP_METHOD] = openZiti.bootstrapMethod
                prefs[Keys.OPENZITI_IDENTITY_FORMAT] = openZiti.identityFormat
                prefs[Keys.OPENZITI_IDENTITY_JSON] = openZiti.identityData
            } else {
                prefs.remove(Keys.OPENZITI_SERVICE_NAME)
                prefs.remove(Keys.OPENZITI_INTERCEPT_URL)
                prefs.remove(Keys.OPENZITI_BOOTSTRAP_METHOD)
                prefs.remove(Keys.OPENZITI_IDENTITY_FORMAT)
                prefs.remove(Keys.OPENZITI_IDENTITY_JSON)
            }
        }
    }

    suspend fun saveSelectedAccount(accountId: String) {
        context.dataStore.edit { prefs ->
            prefs[Keys.SELECTED_ACCOUNT_ID] = accountId
        }
    }

    suspend fun saveAiUserProfile(profile: AiUserProfile) {
        context.dataStore.edit { prefs ->
            prefs[Keys.AI_OPERATOR_NAME] = profile.operatorName
            prefs[Keys.AI_TEAM_NAME] = profile.teamName
            prefs[Keys.AI_USER_NOTES] = profile.notes
        }
    }

    suspend fun saveCustomModels(models: List<CustomModelPreset>) {
        val sanitized = models
            .map {
                it.copy(
                    providerKey = it.providerKey.trim().ifBlank { "custom" },
                    providerName = it.providerName.trim(),
                    modelName = it.modelName.trim(),
                    baseUrl = it.baseUrl.trim(),
                )
            }
            .filter { it.providerName.isNotBlank() && it.modelName.isNotBlank() && it.baseUrl.isNotBlank() }
            .distinctBy { it.stableId }

        context.dataStore.edit { prefs ->
            prefs[Keys.AI_CUSTOM_MODELS] = gson.toJson(sanitized)
        }
    }

    suspend fun clearPairing() {
        context.dataStore.edit { prefs ->
            prefs.remove(Keys.BRIDGE_URL)
            prefs.remove(Keys.ACCESS_TOKEN)
            prefs.remove(Keys.DEVICE_ID)
            prefs.remove(Keys.DEVICE_NAME)
            prefs.remove(Keys.SELECTED_ACCOUNT_ID)
            prefs.remove(Keys.PAIRED_AT)
            prefs.remove(Keys.TRANSPORT_MODE)
            prefs.remove(Keys.OPENZITI_SERVICE_NAME)
            prefs.remove(Keys.OPENZITI_INTERCEPT_URL)
            prefs.remove(Keys.OPENZITI_BOOTSTRAP_METHOD)
            prefs.remove(Keys.OPENZITI_IDENTITY_FORMAT)
            prefs.remove(Keys.OPENZITI_IDENTITY_JSON)
        }
    }

    private fun parseCustomModels(raw: String?): List<CustomModelPreset> {
        if (raw.isNullOrBlank()) return emptyList()
        return runCatching {
            gson.fromJson<List<CustomModelPreset>>(raw, customModelListType).orEmpty()
        }.getOrDefault(emptyList())
    }

    private object Keys {
        val BRIDGE_URL = stringPreferencesKey("bridge_url")
        val ACCESS_TOKEN = stringPreferencesKey("access_token")
        val DEVICE_ID = stringPreferencesKey("device_id")
        val DEVICE_NAME = stringPreferencesKey("device_name")
        val SELECTED_ACCOUNT_ID = stringPreferencesKey("selected_account_id")
        val PAIRED_AT = longPreferencesKey("paired_at")
        val TRANSPORT_MODE = stringPreferencesKey("transport_mode")
        val OPENZITI_SERVICE_NAME = stringPreferencesKey("openziti_service_name")
        val OPENZITI_INTERCEPT_URL = stringPreferencesKey("openziti_intercept_url")
        val OPENZITI_BOOTSTRAP_METHOD = stringPreferencesKey("openziti_bootstrap_method")
        val OPENZITI_IDENTITY_FORMAT = stringPreferencesKey("openziti_identity_format")
        val OPENZITI_IDENTITY_JSON = stringPreferencesKey("openziti_identity_json")
        val AI_OPERATOR_NAME = stringPreferencesKey("ai_operator_name")
        val AI_TEAM_NAME = stringPreferencesKey("ai_team_name")
        val AI_USER_NOTES = stringPreferencesKey("ai_user_notes")
        val AI_CUSTOM_MODELS = stringPreferencesKey("ai_custom_models")
    }
}
