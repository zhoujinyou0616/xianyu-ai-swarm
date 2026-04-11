package com.zeelin.xianyu.ui.screens

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.zeelin.xianyu.client.RemoteAccount
import com.zeelin.xianyu.client.RemoteConversation
import com.zeelin.xianyu.data.preferences.CompanionConfig
import com.zeelin.xianyu.data.repository.AdminRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class MessagesViewModel @Inject constructor(
    private val adminRepository: AdminRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(MessagesUiState())
    val uiState: StateFlow<MessagesUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            adminRepository.config.collectLatest { config ->
                _uiState.update {
                    it.copy(
                        config = config,
                        isPaired = config.isPaired,
                    )
                }
                if (config.isPaired) {
                    refresh(forceSelectedAccount = config.selectedAccountId.takeIf { it.isNotBlank() })
                } else {
                    _uiState.value = MessagesUiState(config = config)
                }
            }
        }
    }

    fun refresh(forceSelectedAccount: String? = null) {
        viewModelScope.launch {
            if (!_uiState.value.isPaired) return@launch
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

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

            val conversations = if (selectedId.isNotBlank()) {
                adminRepository.getConversations(selectedId).getOrElse { error ->
                    _uiState.update { it.copy(isLoading = false, errorMessage = error.message ?: "加载会话列表失败") }
                    return@launch
                }
            } else {
                emptyList()
            }

            _uiState.update {
                it.copy(
                    isLoading = false,
                    accounts = accounts,
                    selectedAccountId = selectedId,
                    conversations = conversations,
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
}

data class MessagesUiState(
    val isLoading: Boolean = false,
    val isPaired: Boolean = false,
    val config: CompanionConfig = CompanionConfig(),
    val accounts: List<RemoteAccount> = emptyList(),
    val selectedAccountId: String = "",
    val conversations: List<RemoteConversation> = emptyList(),
    val errorMessage: String? = null,
)
