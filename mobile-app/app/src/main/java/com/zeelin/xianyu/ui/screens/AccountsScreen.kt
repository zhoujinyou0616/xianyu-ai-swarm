package com.zeelin.xianyu.ui.screens

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.Link
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.hilt.navigation.compose.hiltViewModel
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import com.zeelin.xianyu.ui.components.EmptyState
import com.zeelin.xianyu.ui.components.LabeledValue
import com.zeelin.xianyu.ui.components.SectionCard
import com.zeelin.xianyu.ui.theme.BrandBlue
import com.zeelin.xianyu.ui.theme.BrandGreen

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AccountsScreen(
    viewModel: AccountsViewModel = hiltViewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()
    val context = LocalContext.current
    val scanOptions = remember {
        ScanOptions().apply {
            setDesiredBarcodeFormats(ScanOptions.QR_CODE)
            setPrompt("请将后台二维码放入取景框")
            setBeepEnabled(false)
            setOrientationLocked(false)
        }
    }
    val scanLauncher = rememberLauncherForActivityResult(ScanContract()) { result ->
        val contents = result.contents
        when {
            contents.isNullOrBlank() -> viewModel.showPairingError("已取消扫码，或未识别到二维码")
            else -> viewModel.pairWithQr(contents)
        }
    }
    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { granted ->
        if (granted) {
            scanLauncher.launch(scanOptions)
        } else {
            viewModel.showPairingError("没有相机权限，无法扫描后台二维码")
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("账号与连接", fontWeight = FontWeight.Bold)
                        Text(
                            text = "扫码绑定运营后台，并查看闲鱼账号在线状态。",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                },
                actions = {
                    if (uiState.isPaired) {
                        IconButton(onClick = viewModel::refresh) {
                            Icon(Icons.Default.Refresh, contentDescription = "刷新")
                        }
                    }
                },
            )
        },
    ) { paddingValues ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(paddingValues),
            contentPadding = PaddingValues(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            // ── 设备绑定（已绑定时默认折叠） ──
            item {
                var deviceExpanded by remember { mutableStateOf(!uiState.isPaired) }

                SectionCard(
                    title = "设备绑定",
                    subtitle = if (uiState.isPaired) {
                        "已绑定 · ${uiState.backendHealth}"
                    } else {
                        "扫描后台二维码完成绑定"
                    },
                ) {
                    if (uiState.isPaired) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { deviceExpanded = !deviceExpanded },
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                text = uiState.config.bridgeUrl,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.weight(1f),
                            )
                            Icon(
                                if (deviceExpanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                                contentDescription = null,
                                modifier = Modifier.size(20.dp),
                            )
                        }
                        AnimatedVisibility(visible = deviceExpanded) {
                            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                LabeledValue("设备名称", uiState.config.deviceName.ifBlank { uiState.config.deviceId })
                                LabeledValue("连接状态", uiState.backendHealth)
                                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                                    OutlinedButton(onClick = viewModel::refresh) {
                                        Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                                        Spacer(Modifier.width(6.dp))
                                        Text("刷新")
                                    }
                                    OutlinedButton(onClick = viewModel::disconnect) {
                                        Text("解除绑定")
                                    }
                                }
                            }
                        }
                    } else {
                        Button(
                            onClick = {
                                viewModel.clearPairingFeedback()
                                val hasCamera = context.packageManager.hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)
                                if (!hasCamera) {
                                    viewModel.showPairingError("当前设备没有可用相机")
                                    return@Button
                                }
                                val cameraGranted = ContextCompat.checkSelfPermission(
                                    context,
                                    Manifest.permission.CAMERA,
                                ) == PackageManager.PERMISSION_GRANTED
                                if (cameraGranted) {
                                    scanLauncher.launch(scanOptions)
                                } else {
                                    permissionLauncher.launch(Manifest.permission.CAMERA)
                                }
                            },
                            enabled = !uiState.isPairing,
                        ) {
                            Icon(Icons.Default.Link, contentDescription = null, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.width(8.dp))
                            Text("扫描后台二维码")
                        }
                    }

                    uiState.successMessage?.let {
                        Text(text = it, color = BrandGreen, style = MaterialTheme.typography.bodySmall)
                    }
                    uiState.errorMessage?.let {
                        Text(text = it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                    }
                }
            }

            // ── 账号列表 ──
            if (!uiState.isPaired) {
                item {
                    EmptyState(
                        title = "尚未同步账号",
                        subtitle = "完成扫码绑定后，这里会显示后台账号列表。",
                    )
                }
            } else {
                items(uiState.accounts, key = { it.id }) { account ->
                    CompactAccountCard(
                        account = account,
                        isWorking = uiState.workingAccountId == account.id,
                        onStart = { viewModel.startAccount(account.id) },
                        onStop = { viewModel.stopAccount(account.id) },
                    )
                }
            }
        }
    }
}

@Composable
private fun CompactAccountCard(
    account: com.zeelin.xianyu.client.RemoteAccount,
    isWorking: Boolean,
    onStart: () -> Unit,
    onStop: () -> Unit,
) {
    var expanded by remember { mutableStateOf(false) }
    val online = account.connected
    val dotColor = if (online) BrandGreen else MaterialTheme.colorScheme.error

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp)) {
            // ── 单行摘要（始终可见） ──
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { expanded = !expanded },
                verticalAlignment = Alignment.CenterVertically,
            ) {
                // 状态圆点
                Surface(
                    modifier = Modifier
                        .size(10.dp)
                        .clip(CircleShape),
                    color = dotColor,
                    content = {},
                )
                Spacer(Modifier.width(10.dp))
                // 昵称
                Text(
                    text = account.nickname ?: account.xianyu_id ?: account.id.take(6),
                    style = MaterialTheme.typography.bodyLarge,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.weight(1f),
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                // 模式标签
                Surface(
                    color = BrandBlue.copy(alpha = 0.1f),
                    contentColor = BrandBlue,
                    shape = RoundedCornerShape(999.dp),
                ) {
                    Text(
                        text = autoModeLabel(account.auto_mode),
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                        style = MaterialTheme.typography.labelSmall,
                        fontWeight = FontWeight.Medium,
                    )
                }
                Spacer(Modifier.width(8.dp))
                Icon(
                    if (expanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                    contentDescription = null,
                    modifier = Modifier.size(20.dp),
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            // ── 展开详情 ──
            AnimatedVisibility(visible = expanded) {
                Column(
                    modifier = Modifier.padding(top = 10.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    account.xianyu_id?.let {
                        LabeledValue("闲鱼 ID", it)
                    }
                    Surface(
                        color = dotColor.copy(alpha = 0.1f),
                        contentColor = dotColor,
                        shape = RoundedCornerShape(999.dp),
                    ) {
                        Text(
                            text = if (online) "在线" else "离线",
                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp),
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Medium,
                        )
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        OutlinedButton(
                            onClick = onStart,
                            enabled = !isWorking,
                        ) {
                            Text("启动")
                        }
                        OutlinedButton(
                            onClick = onStop,
                            enabled = !isWorking,
                        ) {
                            Text("停止")
                        }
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
