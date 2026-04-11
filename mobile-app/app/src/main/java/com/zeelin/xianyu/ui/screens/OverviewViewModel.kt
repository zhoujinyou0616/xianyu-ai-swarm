package com.zeelin.xianyu.ui.screens

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.zeelin.xianyu.client.RemoteAccount
import com.zeelin.xianyu.client.RemoteDailyStats
import com.zeelin.xianyu.client.RemoteSummaryStats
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
class OverviewViewModel @Inject constructor(
    private val adminRepository: AdminRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(OverviewUiState())
    val uiState: StateFlow<OverviewUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            adminRepository.config.collectLatest { config ->
                _uiState.update {
                    it.copy(
                        config = config,
                        isPaired = config.isPaired,
                        errorMessage = null,
                    )
                }
                if (config.isPaired) {
                    refresh()
                } else {
                    _uiState.update {
                        it.copy(
                            summary = null,
                            dailyStats = null,
                            accounts = emptyList(),
                            isLoading = false,
                        )
                    }
                }
            }
        }
    }

    fun refresh() {
        viewModelScope.launch {
            if (!_uiState.value.isPaired) return@launch
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }

            val accounts = adminRepository.getAccounts().getOrElse { error ->
                _uiState.update {
                    it.copy(isLoading = false, errorMessage = error.message ?: "加载账号摘要失败")
                }
                return@launch
            }
            val summary = adminRepository.getSummary().getOrElse { error ->
                _uiState.update {
                    it.copy(isLoading = false, errorMessage = error.message ?: "加载运营摘要失败")
                }
                return@launch
            }
            val dailyStats = adminRepository.getDailyStats().getOrNull()

            _uiState.update {
                it.copy(
                    isLoading = false,
                    accounts = accounts,
                    summary = summary,
                    dailyStats = dailyStats,
                )
            }
        }
    }
}

data class OverviewUiState(
    val isLoading: Boolean = false,
    val isPaired: Boolean = false,
    val config: CompanionConfig = CompanionConfig(),
    val accounts: List<RemoteAccount> = emptyList(),
    val summary: RemoteSummaryStats? = null,
    val dailyStats: RemoteDailyStats? = null,
    val errorMessage: String? = null,
)
