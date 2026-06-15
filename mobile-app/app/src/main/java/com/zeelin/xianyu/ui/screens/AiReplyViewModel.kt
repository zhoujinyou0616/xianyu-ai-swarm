package com.zeelin.xianyu.ui.screens

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.zeelin.xianyu.client.LlmSettingsResponse
import com.zeelin.xianyu.client.RemoteAccount
import com.zeelin.xianyu.client.StrategyResponse
import com.zeelin.xianyu.data.preferences.AiUserProfile
import com.zeelin.xianyu.data.preferences.CompanionConfig
import com.zeelin.xianyu.data.preferences.CustomModelPreset
import com.zeelin.xianyu.data.repository.AdminRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class ModelProviderPreset(
    val key: String,
    val label: String,
    val baseUrl: String,
    val models: List<String>,
    val defaultFastModel: String,
    val defaultDeepModel: String,
)

data class ModelChoice(
    val providerKey: String,
    val providerLabel: String,
    val modelName: String,
    val baseUrl: String,
    val isCustom: Boolean = false,
)

data class CustomModelDraft(
    val providerName: String = "",
    val baseUrl: String = "",
    val modelName: String = "",
)

val DefaultDomesticProviders = listOf(
    ModelProviderPreset(
        key = "dashscope",
        label = "阿里百炼 / 通义千问",
        baseUrl = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        models = listOf("qwen-turbo", "qwen-plus", "qwen-max", "qwen-long"),
        defaultFastModel = "qwen-turbo",
        defaultDeepModel = "qwen-plus",
    ),
    ModelProviderPreset(
        key = "deepseek",
        label = "DeepSeek",
        baseUrl = "https://api.deepseek.com/v1",
        models = listOf("deepseek-chat", "deepseek-reasoner"),
        defaultFastModel = "deepseek-chat",
        defaultDeepModel = "deepseek-reasoner",
    ),
    ModelProviderPreset(
        key = "zhipu",
        label = "智谱 AI / GLM",
        baseUrl = "https://open.bigmodel.cn/api/coding/paas/v4",
        models = listOf("glm-4-flash", "glm-4-air", "glm-4-plus"),
        defaultFastModel = "glm-4-flash",
        defaultDeepModel = "glm-4-plus",
    ),
    ModelProviderPreset(
        key = "moonshot",
        label = "月之暗面 / Kimi",
        baseUrl = "https://api.moonshot.cn/v1",
        models = listOf("moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"),
        defaultFastModel = "moonshot-v1-8k",
        defaultDeepModel = "moonshot-v1-128k",
    ),
    ModelProviderPreset(
        key = "volcengine",
        label = "火山方舟 / 豆包",
        baseUrl = "https://ark.cn-beijing.volces.com/api/v3",
        models = listOf(
            "doubao-1-5-lite-32k-250115",
            "doubao-1-5-pro-32k-250115",
            "doubao-1-5-pro-256k-250115",
        ),
        defaultFastModel = "doubao-1-5-lite-32k-250115",
        defaultDeepModel = "doubao-1-5-pro-256k-250115",
    ),
    ModelProviderPreset(
        key = "qianfan",
        label = "百度千帆 / 文心",
        baseUrl = "https://qianfan.baidubce.com/v2",
        models = listOf("ernie-speed-128k", "ernie-4.0-turbo-8k", "ernie-4.0-8k"),
        defaultFastModel = "ernie-speed-128k",
        defaultDeepModel = "ernie-4.0-8k",
    ),
)

fun providerPresets(customModels: List<CustomModelPreset>): List<ModelProviderPreset> {
    return if (customModels.isNotEmpty()) {
        DefaultDomesticProviders + ModelProviderPreset(
            key = "custom",
            label = "自定义模型库",
            baseUrl = "",
            models = customModels.map { it.modelName }.distinct(),
            defaultFastModel = customModels.firstOrNull()?.modelName.orEmpty(),
            defaultDeepModel = customModels.getOrNull(1)?.modelName
                ?: customModels.firstOrNull()?.modelName.orEmpty(),
        )
    } else {
        DefaultDomesticProviders
    }
}

fun modelChoices(
    providerKey: String,
    customModels: List<CustomModelPreset>,
): List<ModelChoice> {
    val presetChoices = DefaultDomesticProviders
        .firstOrNull { it.key == providerKey }
        ?.let { provider ->
            provider.models.map { model ->
                ModelChoice(
                    providerKey = provider.key,
                    providerLabel = provider.label,
                    modelName = model,
                    baseUrl = provider.baseUrl,
                )
            }
        }
        .orEmpty()

    val customChoices = when (providerKey) {
        "custom" -> customModels
        else -> customModels.filter { it.providerKey == providerKey }
    }.map {
        ModelChoice(
            providerKey = if (it.providerKey.isBlank()) "custom" else it.providerKey,
            providerLabel = it.providerName.ifBlank { "自定义模型" },
            modelName = it.modelName,
            baseUrl = it.baseUrl,
            isCustom = true,
        )
    }

    return (presetChoices + customChoices).distinctBy { "${it.providerKey}|${it.modelName}|${it.baseUrl}" }
}

fun inferProviderKey(
    llmSettings: LlmSettingsResponse,
    customModels: List<CustomModelPreset>,
): String {
    val normalizedBaseUrl = llmSettings.llm_base_url.trim().trimEnd('/')
    val modelCandidates = setOf(llmSettings.llm_model_fast, llmSettings.llm_model_deep)
        .filter { it.isNotBlank() }

    customModels.firstOrNull { preset ->
        preset.baseUrl.trim().trimEnd('/') == normalizedBaseUrl &&
            modelCandidates.contains(preset.modelName)
    }?.let { match ->
        return if (DefaultDomesticProviders.any { it.key == match.providerKey }) {
            match.providerKey
        } else {
            "custom"
        }
    }

    DefaultDomesticProviders.firstOrNull { provider ->
        normalizedBaseUrl == provider.baseUrl.trimEnd('/') ||
            provider.models.any { modelCandidates.contains(it) }
    }?.let { provider ->
        return provider.key
    }

    return if (customModels.isNotEmpty()) "custom" else DefaultDomesticProviders.first().key
}

@HiltViewModel
class AiReplyViewModel @Inject constructor(
    private val adminRepository: AdminRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(AiReplyUiState())
    val uiState: StateFlow<AiReplyUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            adminRepository.config.collectLatest { config ->
                _uiState.update { state ->
                    state.copy(
                        config = config,
                        isPaired = config.isPaired,
                    )
                }
                if (config.isPaired) {
                    refresh(forceSelectedAccount = config.selectedAccountId.takeIf { it.isNotBlank() })
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            accounts = emptyList(),
                            selectedAccountId = "",
                            selectedProviderKey = inferProviderKey(it.llmSettings, it.customModels),
                        )
                    }
                }
            }
        }

        viewModelScope.launch {
            adminRepository.aiPreferences.collectLatest { preferences ->
                _uiState.update { state ->
                    state.copy(
                        userProfile = preferences.userProfile,
                        customModels = preferences.customModels,
                        selectedProviderKey = inferProviderKey(state.llmSettings, preferences.customModels),
                    )
                }
            }
        }
    }

    fun refresh(forceSelectedAccount: String? = null) {
        viewModelScope.launch {
            if (!_uiState.value.isPaired) return@launch
            _uiState.update { it.copy(isLoading = true, errorMessage = null, successMessage = null) }

            val accounts = adminRepository.getAccounts().getOrElse { error ->
                _uiState.update { it.copy(isLoading = false, errorMessage = error.message ?: "加载账号列表失败") }
                return@launch
            }
            val selectedId = forceSelectedAccount
                ?: _uiState.value.selectedAccountId.takeIf { id -> accounts.any { it.id == id } }
                ?: accounts.firstOrNull()?.id
                ?: ""

            if (selectedId.isNotBlank()) {
                adminRepository.saveSelectedAccount(selectedId)
            }

            val strategy = if (selectedId.isNotBlank()) {
                adminRepository.getStrategy(selectedId).getOrElse { error ->
                    _uiState.update { it.copy(isLoading = false, errorMessage = error.message ?: "加载回复策略失败") }
                    return@launch
                }
            } else {
                StrategyResponse(account_id = "", auto_mode = "auto")
            }

            val llmSettings = adminRepository.getLlmSettings().getOrElse { error ->
                _uiState.update { it.copy(isLoading = false, errorMessage = error.message ?: "加载模型配置失败") }
                return@launch
            }
            val prompts = adminRepository.getPrompts().getOrElse { error ->
                _uiState.update { it.copy(isLoading = false, errorMessage = error.message ?: "加载提示词失败") }
                return@launch
            }

            val selectedAccount = accounts.firstOrNull { it.id == selectedId }
            _uiState.update {
                it.copy(
                    isLoading = false,
                    accounts = accounts,
                    selectedAccountId = selectedId,
                    strategy = strategy,
                    llmSettings = llmSettings,
                    prompts = prompts.prompts,
                    selectedProviderKey = inferProviderKey(llmSettings, it.customModels),
                    accountNicknameDraft = selectedAccount?.nickname.orEmpty(),
                )
            }
        }
    }

    fun selectAccount(accountId: String) {
        viewModelScope.launch {
            adminRepository.saveSelectedAccount(accountId)
            refresh(forceSelectedAccount = accountId)
        }
    }

    fun updateAutoMode(autoMode: String) {
        _uiState.update { state ->
            state.copy(strategy = state.strategy.copy(auto_mode = autoMode))
        }
    }

    fun updateUserProfile(
        operatorName: String = _uiState.value.userProfile.operatorName,
        teamName: String = _uiState.value.userProfile.teamName,
        notes: String = _uiState.value.userProfile.notes,
    ) {
        _uiState.update {
            it.copy(
                userProfile = it.userProfile.copy(
                    operatorName = operatorName,
                    teamName = teamName,
                    notes = notes,
                ),
            )
        }
    }

    fun saveUserProfile() {
        viewModelScope.launch {
            adminRepository.saveAiUserProfile(_uiState.value.userProfile)
            _uiState.update {
                it.copy(
                    successMessage = "用户信息已保存",
                    errorMessage = null,
                )
            }
        }
    }

    fun updateAccountNicknameDraft(value: String) {
        _uiState.update { it.copy(accountNicknameDraft = value) }
    }

    fun saveAccountProfile() {
        viewModelScope.launch {
            val accountId = _uiState.value.selectedAccountId
            val nickname = _uiState.value.accountNicknameDraft.trim()
            if (accountId.isBlank()) return@launch
            if (nickname.isBlank()) {
                _uiState.update { it.copy(errorMessage = "账号显示名不能为空", successMessage = null) }
                return@launch
            }
            _uiState.update { it.copy(isSaving = true, errorMessage = null, successMessage = null) }
            val result = adminRepository.updateAccountNickname(accountId, nickname)
            _uiState.update { state ->
                state.copy(
                    isSaving = false,
                    accounts = state.accounts.map { account ->
                        if (account.id == accountId) account.copy(nickname = nickname) else account
                    },
                    errorMessage = result.exceptionOrNull()?.message,
                    successMessage = if (result.isSuccess) "账号信息已保存" else null,
                )
            }
        }
    }

    fun updateLlmDraft(
        baseUrl: String = _uiState.value.llmSettings.llm_base_url,
        apiKey: String = _uiState.value.llmSettings.llm_api_key,
        fastModel: String = _uiState.value.llmSettings.llm_model_fast,
        deepModel: String = _uiState.value.llmSettings.llm_model_deep,
    ) {
        val nextSettings = _uiState.value.llmSettings.copy(
            llm_base_url = baseUrl,
            llm_api_key = apiKey,
            llm_model_fast = fastModel,
            llm_model_deep = deepModel,
        )
        _uiState.update {
            it.copy(
                llmSettings = nextSettings,
                selectedProviderKey = inferProviderKey(nextSettings, it.customModels),
            )
        }
    }

    fun selectProvider(providerKey: String) {
        val provider = providerPresets(_uiState.value.customModels).firstOrNull { it.key == providerKey }
            ?: return
        val availableChoices = modelChoices(providerKey, _uiState.value.customModels)
        val nextFast = _uiState.value.llmSettings.llm_model_fast
            .takeIf { current -> availableChoices.any { it.modelName == current } }
            ?: availableChoices.firstOrNull()?.modelName
            ?: provider.defaultFastModel
        val nextDeep = _uiState.value.llmSettings.llm_model_deep
            .takeIf { current -> availableChoices.any { it.modelName == current } }
            ?: availableChoices.getOrNull(1)?.modelName
            ?: availableChoices.firstOrNull()?.modelName
            ?: provider.defaultDeepModel

        updateLlmDraft(
            baseUrl = if (provider.baseUrl.isNotBlank()) provider.baseUrl else _uiState.value.llmSettings.llm_base_url,
            apiKey = _uiState.value.llmSettings.llm_api_key,
            fastModel = nextFast,
            deepModel = nextDeep,
        )
        _uiState.update { it.copy(selectedProviderKey = providerKey) }
    }

    fun selectFastModel(choice: ModelChoice) {
        updateLlmDraft(
            baseUrl = choice.baseUrl.ifBlank { _uiState.value.llmSettings.llm_base_url },
            apiKey = _uiState.value.llmSettings.llm_api_key,
            fastModel = choice.modelName,
            deepModel = _uiState.value.llmSettings.llm_model_deep,
        )
        _uiState.update {
            it.copy(
                selectedProviderKey = if (providerPresets(it.customModels).any { preset -> preset.key == choice.providerKey }) {
                    choice.providerKey
                } else {
                    "custom"
                },
            )
        }
    }

    fun selectDeepModel(choice: ModelChoice) {
        updateLlmDraft(
            baseUrl = choice.baseUrl.ifBlank { _uiState.value.llmSettings.llm_base_url },
            apiKey = _uiState.value.llmSettings.llm_api_key,
            fastModel = _uiState.value.llmSettings.llm_model_fast,
            deepModel = choice.modelName,
        )
        _uiState.update {
            it.copy(
                selectedProviderKey = if (providerPresets(it.customModels).any { preset -> preset.key == choice.providerKey }) {
                    choice.providerKey
                } else {
                    "custom"
                },
            )
        }
    }

    fun updateCustomModelDraft(
        providerName: String = _uiState.value.customModelDraft.providerName,
        baseUrl: String = _uiState.value.customModelDraft.baseUrl,
        modelName: String = _uiState.value.customModelDraft.modelName,
    ) {
        _uiState.update {
            it.copy(
                customModelDraft = it.customModelDraft.copy(
                    providerName = providerName,
                    baseUrl = baseUrl,
                    modelName = modelName,
                ),
            )
        }
    }

    fun addCustomModel() {
        viewModelScope.launch {
            val state = _uiState.value
            val providerOptions = providerPresets(state.customModels)
            val providerLabel = state.customModelDraft.providerName.trim()
                .ifBlank {
                    providerOptions.firstOrNull { it.key == state.selectedProviderKey }?.label ?: "自定义模型"
                }
            val providerKey = state.selectedProviderKey.takeIf { key ->
                DefaultDomesticProviders.any { it.key == key }
            } ?: "custom"
            val preset = CustomModelPreset(
                providerKey = providerKey,
                providerName = providerLabel,
                modelName = state.customModelDraft.modelName.trim(),
                baseUrl = state.customModelDraft.baseUrl.trim(),
            )
            if (preset.modelName.isBlank() || preset.baseUrl.isBlank() || preset.providerName.isBlank()) {
                _uiState.update { it.copy(errorMessage = "请完整填写厂商、地址和模型名称", successMessage = null) }
                return@launch
            }
            val nextModels = (state.customModels + preset).distinctBy { it.stableId }
            adminRepository.saveCustomModels(nextModels)
            _uiState.update {
                it.copy(
                    customModels = nextModels,
                    customModelDraft = CustomModelDraft(),
                    successMessage = "已加入自定义模型库",
                    errorMessage = null,
                    selectedProviderKey = inferProviderKey(it.llmSettings, nextModels),
                )
            }
        }
    }

    fun removeCustomModel(stableId: String) {
        viewModelScope.launch {
            val nextModels = _uiState.value.customModels.filterNot { it.stableId == stableId }
            adminRepository.saveCustomModels(nextModels)
            _uiState.update {
                it.copy(
                    customModels = nextModels,
                    successMessage = "已移除自定义模型",
                    errorMessage = null,
                    selectedProviderKey = inferProviderKey(it.llmSettings, nextModels),
                )
            }
        }
    }

    fun saveStrategy() {
        viewModelScope.launch {
            val accountId = _uiState.value.selectedAccountId
            if (accountId.isBlank()) return@launch
            _uiState.update { it.copy(isSaving = true, errorMessage = null, successMessage = null) }
            val result = adminRepository.updateStrategy(accountId, _uiState.value.strategy.auto_mode)
            _uiState.update {
                it.copy(
                    isSaving = false,
                    errorMessage = result.exceptionOrNull()?.message,
                    successMessage = if (result.isSuccess) "AI 回复模式已保存" else null,
                )
            }
        }
    }

    fun saveLlmSettings() {
        viewModelScope.launch {
            val settings = _uiState.value.llmSettings
            _uiState.update { it.copy(isSaving = true, errorMessage = null, successMessage = null) }
            val result = adminRepository.updateLlmSettings(
                baseUrl = settings.llm_base_url,
                apiKey = settings.llm_api_key,
                fastModel = settings.llm_model_fast,
                deepModel = settings.llm_model_deep,
            )
            _uiState.update {
                it.copy(
                    isSaving = false,
                    errorMessage = result.exceptionOrNull()?.message,
                    successMessage = if (result.isSuccess) "模型配置已保存" else null,
                )
            }
        }
    }

    fun togglePromptExpanded(name: String) {
        _uiState.update { state ->
            val current = state.promptExpanded
            val updated = if (name in current) current - name else current + name
            state.copy(
                promptExpanded = updated,
                promptEdits = if (name !in current) {
                    state.promptEdits + (name to (state.prompts[name] ?: ""))
                } else {
                    state.promptEdits
                },
            )
        }
    }

    fun updatePromptDraft(name: String, content: String) {
        _uiState.update { it.copy(promptEdits = it.promptEdits + (name to content)) }
    }

    fun savePrompt(name: String) {
        viewModelScope.launch {
            val content = _uiState.value.promptEdits[name] ?: return@launch
            _uiState.update { it.copy(promptSaving = name, errorMessage = null, successMessage = null) }
            val result = adminRepository.updatePrompt(name, content)
            _uiState.update {
                it.copy(
                    promptSaving = null,
                    errorMessage = if (result.isFailure) result.exceptionOrNull()?.message else null,
                    successMessage = if (result.isSuccess) "提示词已保存" else null,
                    prompts = if (result.isSuccess) it.prompts + (name to content) else it.prompts,
                )
            }
        }
    }
}

data class AiReplyUiState(
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val isPaired: Boolean = false,
    val config: CompanionConfig = CompanionConfig(),
    val accounts: List<RemoteAccount> = emptyList(),
    val selectedAccountId: String = "",
    val strategy: StrategyResponse = StrategyResponse(account_id = "", auto_mode = "auto"),
    val llmSettings: LlmSettingsResponse = LlmSettingsResponse(),
    val prompts: Map<String, String> = emptyMap(),
    val selectedProviderKey: String = DefaultDomesticProviders.first().key,
    val accountNicknameDraft: String = "",
    val userProfile: AiUserProfile = AiUserProfile(),
    val customModels: List<CustomModelPreset> = emptyList(),
    val customModelDraft: CustomModelDraft = CustomModelDraft(),
    val promptEdits: Map<String, String> = emptyMap(),
    val promptExpanded: Set<String> = emptySet(),
    val promptSaving: String? = null,
    val errorMessage: String? = null,
    val successMessage: String? = null,
)
