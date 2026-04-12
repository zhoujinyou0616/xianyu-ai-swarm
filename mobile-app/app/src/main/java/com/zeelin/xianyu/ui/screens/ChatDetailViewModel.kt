package com.zeelin.xianyu.ui.screens

import android.net.Uri
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.zeelin.xianyu.client.RemoteMessage
import com.zeelin.xianyu.data.repository.AdminRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

@HiltViewModel
class ChatDetailViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val adminRepository: AdminRepository,
) : ViewModel() {

    private val accountId: String = savedStateHandle["accountId"] ?: ""
    private val conversationId: String = savedStateHandle["conversationId"] ?: ""
    private val peerUserId: String = savedStateHandle["peerUserId"] ?: ""
    private val peerLabel: String = Uri.decode(savedStateHandle["peerLabel"] ?: peerUserId)

    private val _uiState = MutableStateFlow(
        ChatDetailUiState(
            accountId = accountId,
            conversationId = conversationId,
            peerUserId = peerUserId,
            peerLabel = peerLabel,
        ),
    )
    val uiState: StateFlow<ChatDetailUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            if (accountId.isBlank() || conversationId.isBlank()) return@launch
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val messages = adminRepository.getMessages(accountId, conversationId).getOrElse { error ->
                _uiState.update {
                    it.copy(isLoading = false, errorMessage = error.message ?: "加载会话消息失败")
                }
                return@launch
            }

            val segmentCarrier = messages.lastOrNull {
                it.customer_tags.isNotEmpty() || !it.customer_level.isNullOrBlank()
            }
            val resolvedPeerLabel = segmentCarrier?.peer_display_name
                ?: segmentCarrier?.peer_nickname
                ?: _uiState.value.peerLabel

            _uiState.update {
                it.copy(
                    isLoading = false,
                    messages = messages,
                    peerLabel = resolvedPeerLabel,
                    customerLevel = segmentCarrier?.customer_level,
                    customerTags = segmentCarrier?.customer_tags.orEmpty(),
                    purchaseCount = segmentCarrier?.purchase_count ?: 0,
                    totalSpent = segmentCarrier?.total_spent ?: 0.0,
                )
            }
        }
    }

    fun sendReply(content: String) {
        viewModelScope.launch {
            if (content.isBlank()) return@launch
            _uiState.update { it.copy(isSending = true, errorMessage = null) }
            val result = adminRepository.sendMessage(
                accountId = accountId,
                conversationId = conversationId,
                peerUserId = peerUserId,
                content = content,
            )
            if (result.isFailure) {
                _uiState.update {
                    it.copy(isSending = false, errorMessage = result.exceptionOrNull()?.message ?: "发送消息失败")
                }
                return@launch
            }
            _uiState.update { it.copy(isSending = false) }
            refresh()
        }
    }
}

data class ChatDetailUiState(
    val isLoading: Boolean = false,
    val isSending: Boolean = false,
    val accountId: String = "",
    val conversationId: String = "",
    val peerUserId: String = "",
    val peerLabel: String = "",
    val customerLevel: String? = null,
    val customerTags: List<String> = emptyList(),
    val purchaseCount: Int = 0,
    val totalSpent: Double = 0.0,
    val messages: List<RemoteMessage> = emptyList(),
    val errorMessage: String? = null,
)
