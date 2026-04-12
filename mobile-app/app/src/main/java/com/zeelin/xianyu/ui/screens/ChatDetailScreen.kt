package com.zeelin.xianyu.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Send
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.navigation.NavController
import com.zeelin.xianyu.client.RemoteMessage
import com.zeelin.xianyu.ui.components.EmptyState
import com.zeelin.xianyu.ui.components.StatusChip
import com.zeelin.xianyu.ui.theme.BrandBlue
import com.zeelin.xianyu.ui.theme.BrandPurple
import com.zeelin.xianyu.ui.theme.ShellBackground
import com.zeelin.xianyu.ui.theme.TextMuted
import com.zeelin.xianyu.util.formatServerTimestamp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ChatDetailScreen(
    navController: NavController,
    viewModel: ChatDetailViewModel = hiltViewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()
    var input by remember { mutableStateOf("") }

    Scaffold(
        containerColor = ShellBackground,
        topBar = {
            TopAppBar(
                title = {
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(uiState.peerLabel.ifBlank { "会话详情" }, fontWeight = FontWeight.Bold)
                        Text(
                            text = "闲鱼ID ${uiState.peerUserId}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                },
                navigationIcon = {
                    IconButton(onClick = { navController.navigateUp() }) {
                        Icon(Icons.Default.ArrowBack, contentDescription = "返回")
                    }
                },
            )
        },
        bottomBar = {
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .navigationBarsPadding(),
                color = MaterialTheme.colorScheme.surface,
                shadowElevation = 0.dp,
            ) {
                Column(
                    modifier = Modifier.padding(horizontal = 16.dp, vertical = 14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    uiState.errorMessage?.let {
                        Text(
                            text = it,
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.Bottom,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        OutlinedTextField(
                            value = input,
                            onValueChange = { input = it },
                            modifier = Modifier.weight(1f),
                            placeholder = { Text("输入人工回复内容") },
                            maxLines = 4,
                            shape = RoundedCornerShape(22.dp),
                        )
                        FilledIconButton(
                            onClick = {
                                viewModel.sendReply(input)
                                input = ""
                            },
                            enabled = input.isNotBlank() && !uiState.isSending,
                            modifier = Modifier.size(52.dp),
                        ) {
                            Icon(Icons.Default.Send, contentDescription = "发送")
                        }
                    }
                }
            }
        },
    ) { paddingValues ->
        when {
            uiState.isLoading -> {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(paddingValues),
                    contentAlignment = Alignment.Center,
                ) {
                    CircularProgressIndicator()
                }
            }

            uiState.messages.isEmpty() -> {
                EmptyState(
                    title = "暂无消息记录",
                    subtitle = "这个会话还没有可展示的聊天内容。",
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(paddingValues)
                        .padding(20.dp),
                )
            }

            else -> {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(ShellBackground)
                        .padding(paddingValues),
                    contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 18.dp, bottom = 118.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    item {
                        ConversationBanner(
                            peerLabel = uiState.peerLabel,
                            peerUserId = uiState.peerUserId,
                            customerLevel = uiState.customerLevel,
                            customerTags = uiState.customerTags,
                            purchaseCount = uiState.purchaseCount,
                            totalSpent = uiState.totalSpent,
                        )
                    }

                    items(uiState.messages, key = { it.id }) { message ->
                        MessageBubbleCard(
                            message = message,
                            fallbackPeerLabel = uiState.peerLabel,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ConversationBanner(
    peerLabel: String,
    peerUserId: String,
    customerLevel: String?,
    customerTags: List<String>,
    purchaseCount: Int,
    totalSpent: Double,
) {
    val summaryTags = buildList {
        customerLevel?.takeIf { it.isNotBlank() }?.let { add(it) }
        customerTags.filter { it.isNotBlank() }.forEach { add(it) }
    }.distinct().take(5)

    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(24.dp),
        color = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 18.dp, vertical = 16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                text = peerLabel.ifBlank { "买家会话" },
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
            )
            Text(
                text = "当前窗口展示完整聊天记录，买家、AI 和人工消息按发送方区分显示。",
                style = MaterialTheme.typography.bodySmall,
                color = TextMuted,
            )
            Text(
                text = "闲鱼ID $peerUserId",
                style = MaterialTheme.typography.bodySmall,
                color = TextMuted,
            )
            if (summaryTags.isNotEmpty() || purchaseCount > 0 || totalSpent > 0) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    summaryTags.forEach { tag ->
                        StatusChip(text = tag, color = BrandBlue)
                    }
                    if (purchaseCount > 0) {
                        StatusChip(text = "成交 ${purchaseCount} 次", color = BrandPurple)
                    }
                    if (totalSpent > 0) {
                        StatusChip(text = "累计 ¥${totalSpent.toInt()}", color = BrandBlue)
                    }
                }
            }
        }
    }
}

@Composable
private fun MessageBubbleCard(
    message: RemoteMessage,
    fallbackPeerLabel: String,
) {
    val isInbound = message.direction == "inbound"
    val senderName = when {
        !message.sender_display_name.isNullOrBlank() -> message.sender_display_name
        isInbound -> message.peer_display_name ?: message.peer_nickname ?: fallbackPeerLabel.ifBlank { "买家" }
        message.sender_type == "ai" -> "AI 助理"
        message.sender_type == "manual" -> message.account_nickname ?: "人工客服"
        else -> "系统消息"
    }
    val roleText = when {
        isInbound -> "买家"
        message.sender_type == "ai" -> "AI 回复"
        message.sender_type == "manual" -> "人工发送"
        else -> "系统"
    }
    val bubbleColor = when {
        isInbound -> MaterialTheme.colorScheme.surface
        message.sender_type == "manual" -> BrandPurple.copy(alpha = 0.14f)
        else -> BrandBlue.copy(alpha = 0.12f)
    }
    val accentColor = when {
        isInbound -> MaterialTheme.colorScheme.onSurface
        message.sender_type == "manual" -> BrandPurple
        else -> BrandBlue
    }

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = if (isInbound) Arrangement.Start else Arrangement.End,
        verticalAlignment = Alignment.Bottom,
    ) {
        if (isInbound) {
            SenderAvatar(
                text = senderName.take(1),
                background = BrandBlue.copy(alpha = 0.12f),
                contentColor = BrandBlue,
            )
        }

        Surface(
            modifier = Modifier
                .padding(horizontal = 10.dp)
                .fillMaxWidth(0.84f),
            shape = RoundedCornerShape(
                topStart = 24.dp,
                topEnd = 24.dp,
                bottomStart = if (isInbound) 8.dp else 24.dp,
                bottomEnd = if (isInbound) 24.dp else 8.dp,
            ),
            color = bubbleColor,
            tonalElevation = 0.dp,
            shadowElevation = 0.dp,
        ) {
            Column(
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = senderName,
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.SemiBold,
                        color = accentColor,
                    )
                    Text(
                        text = roleText,
                        style = MaterialTheme.typography.labelMedium,
                        color = accentColor.copy(alpha = 0.78f),
                    )
                }
                Text(
                    text = message.content.orEmpty(),
                    style = MaterialTheme.typography.bodyLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    val status = when (message.processing_track) {
                        "fast" -> "快速"
                        "negotiation" -> "议价"
                        "deep" -> "深度"
                        else -> null
                    }
                    Text(
                        text = status ?: "消息",
                        style = MaterialTheme.typography.bodySmall,
                        color = TextMuted,
                    )
                    Text(
                        text = formatServerTimestamp(message.created_at),
                        style = MaterialTheme.typography.bodySmall,
                        color = TextMuted,
                        textAlign = TextAlign.End,
                    )
                }
            }
        }

        if (!isInbound) {
            SenderAvatar(
                text = senderName.take(1),
                background = accentColor.copy(alpha = 0.14f),
                contentColor = accentColor,
            )
        }
    }
}

@Composable
private fun SenderAvatar(
    text: String,
    background: Color,
    contentColor: Color,
) {
    Box(
        modifier = Modifier
            .size(38.dp)
            .clip(CircleShape)
            .background(background),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = text,
            color = contentColor,
            fontWeight = FontWeight.Bold,
            style = MaterialTheme.typography.labelLarge,
        )
    }
}
