package com.zeelin.xianyu.ui.screens

import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.navigation.NavController
import com.zeelin.xianyu.client.RemoteConversation
import com.zeelin.xianyu.ui.components.EmptyState
import com.zeelin.xianyu.ui.components.SectionCard
import com.zeelin.xianyu.ui.components.StatusChip
import com.zeelin.xianyu.ui.theme.BorderSubtle
import com.zeelin.xianyu.ui.theme.BrandBlue
import com.zeelin.xianyu.ui.theme.ShellBackground
import com.zeelin.xianyu.ui.theme.TextMuted
import com.zeelin.xianyu.util.formatServerTimestamp

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MessagesScreen(
    navController: NavController,
    viewModel: MessagesViewModel = hiltViewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("消息中心", fontWeight = FontWeight.Bold)
                        Text(
                            text = if (uiState.isPaired) {
                                "按账号查看会话，优先展示客户姓名、标签和成交属性。"
                            } else {
                                "请先在账号页完成后台绑定。"
                            },
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                },
                actions = {
                    IconButton(onClick = { viewModel.refresh() }, enabled = uiState.isPaired) {
                        Icon(Icons.Default.Refresh, contentDescription = "刷新")
                    }
                },
            )
        },
    ) { paddingValues ->
        when {
            !uiState.isPaired -> {
                EmptyState(
                    title = "尚未绑定后台",
                    subtitle = "到账号页扫码完成绑定后，这里会同步运营后台里的会话与消息。",
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(paddingValues)
                        .padding(20.dp),
                )
            }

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

            else -> {
                LazyColumn(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(ShellBackground)
                        .padding(paddingValues),
                    contentPadding = PaddingValues(20.dp),
                    verticalArrangement = Arrangement.spacedBy(16.dp),
                ) {
                    item {
                        SectionCard(
                            title = "会话账号",
                            subtitle = "先切换店铺，再查看对应买家的会话列表。",
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .horizontalScroll(rememberScrollState()),
                                horizontalArrangement = Arrangement.spacedBy(10.dp),
                            ) {
                                uiState.accounts.forEach { account ->
                                    val selected = account.id == uiState.selectedAccountId
                                    StatusChip(
                                        text = account.nickname ?: account.xianyu_id ?: account.id.take(6),
                                        color = if (selected) BrandBlue else MaterialTheme.colorScheme.onSurfaceVariant,
                                        modifier = Modifier.clickable { viewModel.selectAccount(account.id) },
                                    )
                                }
                            }
                            uiState.errorMessage?.let {
                                Text(
                                    text = it,
                                    color = MaterialTheme.colorScheme.error,
                                    style = MaterialTheme.typography.bodySmall,
                                )
                            }
                        }
                    }

                    if (uiState.conversations.isEmpty()) {
                        item {
                            EmptyState(
                                title = "当前没有会话",
                                subtitle = "账号连接正常后，这里会同步最近买家对话。",
                            )
                        }
                    }

                    items(uiState.conversations, key = { it.conversation_id }) { conversation ->
                        InboxConversationRow(
                            conversation = conversation,
                            onClick = {
                                val displayName = conversation.peer_display_name
                                    ?: conversation.peer_nickname
                                    ?: "买家"
                                navController.navigate(
                                    "chat_detail/${uiState.selectedAccountId}/${conversation.conversation_id}/${conversation.peer_user_id}/${Uri.encode(displayName)}",
                                )
                            },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun InboxConversationRow(
    conversation: RemoteConversation,
    onClick: () -> Unit,
) {
    val displayName = conversation.peer_display_name ?: conversation.peer_nickname ?: "买家"
    val avatarText = displayName.take(1).ifBlank { "买" }
    val visibleTags = conversation.customer_tags.filter { it.isNotBlank() }.distinct().take(4)

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(26.dp),
        tonalElevation = 0.dp,
        shadowElevation = 0.dp,
        color = MaterialTheme.colorScheme.surface,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 18.dp, vertical = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top,
            ) {
                Row(
                    modifier = Modifier.weight(1f),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(
                        modifier = Modifier
                            .size(46.dp)
                            .clip(CircleShape)
                            .background(BrandBlue.copy(alpha = 0.12f)),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(
                            text = avatarText,
                            color = BrandBlue,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                        )
                    }
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            text = displayName,
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Text(
                            text = "闲鱼ID ${conversation.peer_user_id}",
                            style = MaterialTheme.typography.bodySmall,
                            color = TextMuted,
                        )
                    }
                }

                Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(
                        text = formatServerTimestamp(conversation.last_message_at),
                        style = MaterialTheme.typography.bodySmall,
                        color = TextMuted,
                    )
                    StatusChip(
                        text = "${conversation.message_count} 条",
                        color = BrandBlue,
                    )
                }
            }

            if (visibleTags.isNotEmpty() || conversation.purchase_count > 0 || conversation.total_spent > 0) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    visibleTags.forEach { tag ->
                        StatusChip(text = tag, color = BrandBlue)
                    }
                    if (conversation.purchase_count > 0) {
                        StatusChip(
                            text = "成交 ${conversation.purchase_count} 次",
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                    if (conversation.total_spent > 0) {
                        StatusChip(
                            text = "累计 ¥${conversation.total_spent.toInt()}",
                            color = MaterialTheme.colorScheme.secondary,
                        )
                    }
                }
            }

            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                color = ShellBackground,
                tonalElevation = 0.dp,
            ) {
                Column(
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = "最近一条消息",
                        style = MaterialTheme.typography.labelMedium,
                        color = TextMuted,
                    )
                    Text(
                        text = conversation.last_message ?: "暂无消息内容",
                        style = MaterialTheme.typography.bodyMedium,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }

            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(1.dp)
                    .background(BorderSubtle.copy(alpha = 0.55f)),
            )

            Text(
                text = "会话 ${conversation.conversation_id.takeLast(8)} · 点击进入聊天窗口",
                style = MaterialTheme.typography.bodySmall,
                color = TextMuted,
            )
        }
    }
}
