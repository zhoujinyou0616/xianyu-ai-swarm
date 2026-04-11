package com.zeelin.xianyu.ui.screens

import android.Manifest
import android.content.pm.PackageManager
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.material.icons.filled.Link
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.Button
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.core.content.ContextCompat
import androidx.hilt.navigation.compose.hiltViewModel
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import com.zeelin.xianyu.ui.components.EmptyState
import com.zeelin.xianyu.ui.components.LabeledValue
import com.zeelin.xianyu.ui.components.SectionCard
import com.zeelin.xianyu.ui.components.StatusChip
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
                            text = "扫码绑定运营后台，并查看闲鱼账号在线状态",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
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
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            item {
                SectionCard(
                    title = "设备绑定",
                    subtitle = "推荐通过后台二维码完成绑定，无需手动填写地址和令牌。",
                ) {
                    if (!uiState.isPaired) {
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
                            Icon(Icons.Default.Link, contentDescription = null)
                            Text("扫描后台二维码", modifier = Modifier.padding(start = 8.dp))
                        }
                    } else {
                        StatusChip(text = "已绑定", color = BrandGreen)
                        LabeledValue("后台地址", uiState.config.bridgeUrl)
                        LabeledValue("设备名称", uiState.config.deviceName.ifBlank { uiState.config.deviceId })
                        LabeledValue("连接状态", uiState.backendHealth)
                        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            OutlinedButton(onClick = viewModel::refresh) {
                                Icon(Icons.Default.Refresh, contentDescription = null)
                                Text("刷新", modifier = Modifier.padding(start = 8.dp))
                            }
                            OutlinedButton(onClick = viewModel::disconnect) {
                                Text("解除绑定")
                            }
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

            item {
                SectionCard(
                    title = "手机协同能力",
                    subtitle = "开启无障碍服务后，手机端才能执行本机协同操作。",
                ) {
                    StatusChip(
                        text = if (uiState.accessibilityEnabled) "辅助服务已开启" else "辅助服务未开启",
                        color = if (uiState.accessibilityEnabled) BrandGreen else MaterialTheme.colorScheme.error,
                    )
                    OutlinedButton(onClick = {
                        context.startActivity(android.content.Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
                    }) {
                        Text("打开无障碍设置")
                    }
                }
            }

            if (!uiState.isPaired) {
                item {
                    EmptyState(
                        title = "尚未同步账号",
                        subtitle = "完成扫码绑定后，这里会显示后台账号列表。",
                    )
                }
            } else {
                items(uiState.accounts) { account ->
                    SectionCard(
                        title = account.nickname ?: account.xianyu_id ?: account.id.take(6),
                        subtitle = account.xianyu_id ?: "闲鱼账号",
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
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
                        Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            OutlinedButton(
                                onClick = { viewModel.startAccount(account.id) },
                                enabled = uiState.workingAccountId != account.id,
                            ) {
                                Text("启动")
                            }
                            OutlinedButton(
                                onClick = { viewModel.stopAccount(account.id) },
                                enabled = uiState.workingAccountId != account.id,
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
}

private fun autoModeLabel(mode: String): String {
    return when (mode.lowercase()) {
        "auto" -> "全自动"
        "semi" -> "半自动"
        "manual" -> "人工确认"
        else -> mode
    }
}
