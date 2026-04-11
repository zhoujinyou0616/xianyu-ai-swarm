package com.zeelin.xianyu.ui.screens

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.zeelin.xianyu.client.RemoteAccount
import com.zeelin.xianyu.data.preferences.CompanionConfig
import com.zeelin.xianyu.data.repository.AdminRepository
import com.zeelin.xianyu.service.XianyuAccessibilityService
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class AccountsViewModel @Inject constructor(
    private val adminRepository: AdminRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(AccountsUiState())
    val uiState: StateFlow<AccountsUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            adminRepository.config.collectLatest { config ->
                _uiState.update {
                    it.copy(
                        config = config,
                        isPaired = config.isPaired,
                        accessibilityEnabled = XianyuAccessibilityService.isRunning,
                    )
                }
                if (config.isPaired) {
                    refresh()
                } else {
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            accounts = emptyList(),
                            backendHealth = "未连接",
                        )
                    }
                }
            }
        }
    }

    fun refresh() {
        viewModelScope.launch {
            if (!_uiState.value.isPaired) return@launch
            _uiState.update { it.copy(isLoading = true, errorMessage = null, successMessage = null) }

            val health = adminRepository.getHealth().getOrElse { error ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        backendHealth = "不可用",
                        errorMessage = error.message ?: "后台健康检查失败",
                    )
                }
                return@launch
            }
            val accounts = adminRepository.getAccounts().getOrElse { error ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        backendHealth = mapHealthStatus(health),
                        errorMessage = error.message ?: "加载账号列表失败",
                    )
                }
                return@launch
            }

            _uiState.update {
                it.copy(
                    isLoading = false,
                    backendHealth = mapHealthStatus(health),
                    accounts = accounts,
                    accessibilityEnabled = XianyuAccessibilityService.isRunning,
                )
            }
        }
    }

    fun pairWithQr(rawValue: String) {
        viewModelScope.launch {
            _uiState.update { it.copy(isPairing = true, errorMessage = null, successMessage = null) }
            val result = adminRepository.pairWithPayload(rawValue)
            _uiState.update {
                it.copy(
                    isPairing = false,
                    errorMessage = result.exceptionOrNull()?.message,
                    successMessage = if (result.isSuccess) "扫码绑定成功" else null,
                )
            }
            if (result.isSuccess) {
                refresh()
            }
        }
    }

    fun showPairingError(message: String) {
        _uiState.update {
            it.copy(
                isPairing = false,
                errorMessage = message,
                successMessage = null,
            )
        }
    }

    fun clearPairingFeedback() {
        _uiState.update {
            it.copy(
                errorMessage = null,
                successMessage = null,
            )
        }
    }

    fun disconnect() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null, successMessage = null) }
            adminRepository.revokeCurrentDevice()
            _uiState.update {
                it.copy(
                    isLoading = false,
                    isPaired = false,
                    accounts = emptyList(),
                    backendHealth = "已断开",
                    successMessage = "已解除设备绑定",
                )
            }
        }
    }

    fun startAccount(accountId: String) {
        updateAccountAction(accountId, start = true)
    }

    fun stopAccount(accountId: String) {
        updateAccountAction(accountId, start = false)
    }

    private fun updateAccountAction(accountId: String, start: Boolean) {
        viewModelScope.launch {
            _uiState.update { it.copy(workingAccountId = accountId, errorMessage = null, successMessage = null) }
            val result = if (start) {
                adminRepository.startAccount(accountId)
            } else {
                adminRepository.stopAccount(accountId)
            }
            _uiState.update {
                it.copy(
                    workingAccountId = null,
                    errorMessage = result.exceptionOrNull()?.message,
                    successMessage = if (result.isSuccess) {
                        if (start) "已发送账号启动指令" else "已发送账号停止指令"
                    } else null,
                )
            }
            if (result.isSuccess) {
                refresh()
            }
        }
    }

    private fun mapHealthStatus(value: String): String {
        return when (value.lowercase()) {
            "ok", "healthy" -> "正常"
            else -> value
        }
    }
}

data class AccountsUiState(
    val isLoading: Boolean = false,
    val isPairing: Boolean = false,
    val isPaired: Boolean = false,
    val accessibilityEnabled: Boolean = false,
    val backendHealth: String = "未连接",
    val workingAccountId: String? = null,
    val config: CompanionConfig = CompanionConfig(),
    val accounts: List<RemoteAccount> = emptyList(),
    val errorMessage: String? = null,
    val successMessage: String? = null,
)
