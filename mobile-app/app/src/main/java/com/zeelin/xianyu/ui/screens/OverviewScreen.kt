package com.zeelin.xianyu.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Sync
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.zeelin.xianyu.ui.components.EmptyState
import com.zeelin.xianyu.ui.components.LabeledValue
import com.zeelin.xianyu.ui.components.MetricTile
import com.zeelin.xianyu.ui.components.SectionCard
import com.zeelin.xianyu.ui.components.StatusChip
import com.zeelin.xianyu.ui.theme.BrandAmber
import com.zeelin.xianyu.ui.theme.BrandBlue
import com.zeelin.xianyu.ui.theme.BrandGreen
import com.zeelin.xianyu.ui.theme.BrandPurple

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OverviewScreen(
    viewModel: OverviewViewModel = hiltViewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("运营总览", fontWeight = FontWeight.Bold)
                        Text(
                            text = if (uiState.isPaired) "已连接 ${uiState.config.deviceName}" else "等待绑定安卓设备",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                },
                actions = {
                    IconButton(onClick = viewModel::refresh, enabled = uiState.isPaired) {
                        Icon(Icons.Default.Sync, contentDescription = "刷新")
                    }
                },
            )
        },
    ) { paddingValues ->
        if (!uiState.isPaired) {
            EmptyState(
                title = "尚未连接后台",
                subtitle = "先到账号页扫码绑定后台，消息、AI回复和账号状态才会同步到手机。",
                modifier = Modifier
                    .fillMaxSize()
                    .padding(paddingValues)
                    .padding(20.dp),
            )
            return@Scaffold
        }

        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues),
            contentPadding = PaddingValues(20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            item {
                if (uiState.isLoading) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.Center,
                    ) {
                        CircularProgressIndicator()
                    }
                }
            }

            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    MetricTile(
                        label = "在线账号",
                        value = "${uiState.summary?.accounts?.active ?: 0}",
                        modifier = Modifier.weight(1f),
                        accent = listOf(BrandBlue.copy(alpha = 0.18f), BrandBlue.copy(alpha = 0.08f)),
                    )
                    MetricTile(
                        label = "7天消息",
                        value = "${uiState.summary?.messages?.last_7_days ?: 0}",
                        modifier = Modifier.weight(1f),
                        accent = listOf(BrandGreen.copy(alpha = 0.18f), BrandGreen.copy(alpha = 0.08f)),
                    )
                }
            }

            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    MetricTile(
                        label = "议价进行中",
                        value = "${uiState.summary?.negotiations?.active ?: 0}",
                        modifier = Modifier.weight(1f),
                        accent = listOf(BrandPurple.copy(alpha = 0.18f), BrandPurple.copy(alpha = 0.08f)),
                    )
                    MetricTile(
                        label = "今日AI回复",
                        value = "${uiState.dailyStats?.outbound_ai_count ?: 0}",
                        modifier = Modifier.weight(1f),
                        accent = listOf(BrandAmber.copy(alpha = 0.18f), BrandAmber.copy(alpha = 0.08f)),
                    )
                }
            }

            item {
                SectionCard(
                    title = "连接摘要",
                    subtitle = "当前手机绑定的后台地址与运行概况",
                ) {
                    LabeledValue("后台地址", uiState.config.bridgeUrl)
                    LabeledValue("设备ID", uiState.config.deviceId.ifBlank { "-" })
                    LabeledValue("累计客户", "${uiState.summary?.customers?.total ?: 0}")
                    LabeledValue("议价成功", "${uiState.summary?.negotiations?.successful ?: 0}")
                    uiState.errorMessage?.let {
                        Text(
                            text = it,
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                }
            }

            item {
                SectionCard(
                    title = "账号运行状态",
                    subtitle = "保留后台关键在线信息，方便手机快速定位问题",
                ) {}
            }

            items(uiState.accounts) { account ->
                SectionCard(
                    title = account.nickname ?: account.xianyu_id ?: account.id,
                    subtitle = account.xianyu_id ?: "闲鱼账号",
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        StatusChip(
                            text = if (account.connected) "在线" else "离线",
                            color = if (account.connected) BrandGreen else MaterialTheme.colorScheme.error,
                        )
                        StatusChip(
                            text = autoModeLabel(account.auto_mode),
                            color = BrandBlue,
                        )
                    }
                    account.last_error?.takeIf { it.isNotBlank() }?.let {
                        Text(
                            text = it,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.error,
                        )
                    }
                }
            }
        }
    }
}

private fun autoModeLabel(mode: String): String {
    return when (mode.lowercase()) {
        "auto" -> "全自动"
        "semi" -> "半自动"
        "manual" -> "人工确认"
        else -> mode
    }
}
