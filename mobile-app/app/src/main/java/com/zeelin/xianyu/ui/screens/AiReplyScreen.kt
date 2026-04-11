package com.zeelin.xianyu.ui.screens

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Save
import androidx.compose.material3.AssistChip
import androidx.compose.material3.AssistChipDefaults
import androidx.compose.material3.Button
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.zeelin.xianyu.data.preferences.CustomModelPreset
import com.zeelin.xianyu.ui.components.EmptyState
import com.zeelin.xianyu.ui.components.LabeledValue
import com.zeelin.xianyu.ui.components.SectionCard
import com.zeelin.xianyu.ui.theme.BrandBlue
import com.zeelin.xianyu.ui.theme.BrandGreen
import com.zeelin.xianyu.ui.theme.BrandPurple

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AiReplyScreen(
    viewModel: AiReplyViewModel = hiltViewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()
    val providers = providerPresets(uiState.customModels)
    val modelOptions = modelChoices(uiState.selectedProviderKey, uiState.customModels)
    var providerExpanded by remember { mutableStateOf(false) }
    var fastModelExpanded by remember { mutableStateOf(false) }
    var deepModelExpanded by remember { mutableStateOf(false) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("AI 回复配置", fontWeight = FontWeight.Bold)
                        Text(
                            text = "中文化配置页，模型厂商下拉选择，地址自动带出",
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
        if (!uiState.isPaired) {
            EmptyState(
                title = "尚未绑定后台",
                subtitle = "先到账号页扫码，AI 回复配置才会同步到手机。",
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
                SectionCard(
                    title = "管理账号",
                    subtitle = "切换当前店铺后，下面的模式和模型配置会同步到对应账号。",
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        uiState.accounts.forEach { account ->
                            val selected = account.id == uiState.selectedAccountId
                            AssistChip(
                                onClick = { viewModel.selectAccount(account.id) },
                                label = { Text(account.nickname ?: account.xianyu_id ?: account.id.take(6)) },
                                colors = AssistChipDefaults.assistChipColors(
                                    containerColor = if (selected) BrandBlue.copy(alpha = 0.12f) else MaterialTheme.colorScheme.surface,
                                    labelColor = if (selected) BrandBlue else MaterialTheme.colorScheme.onSurface,
                                ),
                            )
                        }
                    }
                }
            }

            item {
                SectionCard(
                    title = "账号与使用人",
                    subtitle = "账号显示名用于消息和会话展示，使用人信息保存在手机端，方便多人运营时区分。",
                ) {
                    val selectedAccount = uiState.accounts.firstOrNull { it.id == uiState.selectedAccountId }
                    OutlinedTextField(
                        value = uiState.accountNicknameDraft,
                        onValueChange = viewModel::updateAccountNicknameDraft,
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("账号显示名") },
                        placeholder = { Text("例如：技术咨询主号") },
                    )
                    LabeledValue("闲鱼 ID", selectedAccount?.xianyu_id ?: "--")
                    LabeledValue("连接状态", if (selectedAccount?.connected == true) "已连接" else "未连接")
                    Button(
                        onClick = viewModel::saveAccountProfile,
                        enabled = !uiState.isSaving && uiState.selectedAccountId.isNotBlank(),
                    ) {
                        Icon(Icons.Default.Save, contentDescription = null)
                        Text("保存账号信息")
                    }

                    OutlinedTextField(
                        value = uiState.userProfile.operatorName,
                        onValueChange = { viewModel.updateUserProfile(operatorName = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("使用人姓名") },
                        placeholder = { Text("例如：运营小林") },
                    )
                    OutlinedTextField(
                        value = uiState.userProfile.teamName,
                        onValueChange = { viewModel.updateUserProfile(teamName = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("团队 / 公司") },
                        placeholder = { Text("例如：售前支持组") },
                    )
                    OutlinedTextField(
                        value = uiState.userProfile.notes,
                        onValueChange = { viewModel.updateUserProfile(notes = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("使用备注") },
                        placeholder = { Text("补充说明当前账号的使用场景") },
                        minLines = 3,
                    )
                    Button(onClick = viewModel::saveUserProfile, enabled = !uiState.isSaving) {
                        Icon(Icons.Default.Save, contentDescription = null)
                        Text("保存用户信息")
                    }
                }
            }

            item {
                SectionCard(
                    title = "自动回复模式",
                    subtitle = "和后台保持一致，可直接在手机端切换自动、半自动和人工确认。",
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        listOf("auto", "semi", "manual").forEach { mode ->
                            val selected = mode == uiState.strategy.auto_mode
                            val tint = when (mode) {
                                "auto" -> BrandGreen
                                "semi" -> BrandPurple
                                else -> BrandBlue
                            }
                            AssistChip(
                                onClick = { viewModel.updateAutoMode(mode) },
                                label = { Text(autoModeLabel(mode)) },
                                colors = AssistChipDefaults.assistChipColors(
                                    containerColor = if (selected) tint.copy(alpha = 0.14f) else MaterialTheme.colorScheme.surface,
                                    labelColor = if (selected) tint else MaterialTheme.colorScheme.onSurface,
                                ),
                            )
                        }
                    }
                    Button(onClick = viewModel::saveStrategy, enabled = !uiState.isSaving) {
                        Icon(Icons.Default.Save, contentDescription = null)
                        Text("保存回复模式")
                    }
                }
            }

            item {
                SectionCard(
                    title = "模型配置",
                    subtitle = "先选国内主流厂商，再选模型。模型地址会自动填入，你只需填写密钥并确认模型。",
                ) {
                    ExposedDropdownMenuBox(
                        expanded = providerExpanded,
                        onExpandedChange = { providerExpanded = !providerExpanded },
                    ) {
                        OutlinedTextField(
                            value = providers.firstOrNull { it.key == uiState.selectedProviderKey }?.label.orEmpty(),
                            onValueChange = {},
                            readOnly = true,
                            modifier = Modifier
                                .fillMaxWidth()
                                .menuAnchor(),
                            label = { Text("模型厂商") },
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = providerExpanded) },
                        )
                        ExposedDropdownMenu(
                            expanded = providerExpanded,
                            onDismissRequest = { providerExpanded = false },
                        ) {
                            providers.forEach { provider ->
                                DropdownMenuItem(
                                    text = { Text(provider.label) },
                                    onClick = {
                                        providerExpanded = false
                                        viewModel.selectProvider(provider.key)
                                    },
                                )
                            }
                        }
                    }

                    OutlinedTextField(
                        value = uiState.llmSettings.llm_base_url,
                        onValueChange = { viewModel.updateLlmDraft(baseUrl = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("模型地址") },
                        placeholder = { Text("选择厂商后自动填入，也支持手动调整") },
                    )
                    OutlinedTextField(
                        value = uiState.llmSettings.llm_api_key,
                        onValueChange = { viewModel.updateLlmDraft(apiKey = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("密钥") },
                        placeholder = { Text("请输入对应厂商的 API Key") },
                    )

                    ExposedDropdownMenuBox(
                        expanded = fastModelExpanded,
                        onExpandedChange = { fastModelExpanded = !fastModelExpanded },
                    ) {
                        OutlinedTextField(
                            value = uiState.llmSettings.llm_model_fast,
                            onValueChange = { viewModel.updateLlmDraft(fastModel = it) },
                            modifier = Modifier
                                .fillMaxWidth()
                                .menuAnchor(),
                            label = { Text("快速模型") },
                            placeholder = { Text("用于日常快速回复") },
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = fastModelExpanded) },
                        )
                        ExposedDropdownMenu(
                            expanded = fastModelExpanded,
                            onDismissRequest = { fastModelExpanded = false },
                        ) {
                            modelOptions.forEach { option ->
                                DropdownMenuItem(
                                    text = {
                                        Column {
                                            Text(option.modelName)
                                            Text(
                                                text = option.providerLabel,
                                                style = MaterialTheme.typography.bodySmall,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            )
                                        }
                                    },
                                    onClick = {
                                        fastModelExpanded = false
                                        viewModel.selectFastModel(option)
                                    },
                                )
                            }
                        }
                    }

                    ExposedDropdownMenuBox(
                        expanded = deepModelExpanded,
                        onExpandedChange = { deepModelExpanded = !deepModelExpanded },
                    ) {
                        OutlinedTextField(
                            value = uiState.llmSettings.llm_model_deep,
                            onValueChange = { viewModel.updateLlmDraft(deepModel = it) },
                            modifier = Modifier
                                .fillMaxWidth()
                                .menuAnchor(),
                            label = { Text("深度模型") },
                            placeholder = { Text("用于复杂问答、长文本和议价策略") },
                            trailingIcon = { ExposedDropdownMenuDefaults.TrailingIcon(expanded = deepModelExpanded) },
                        )
                        ExposedDropdownMenu(
                            expanded = deepModelExpanded,
                            onDismissRequest = { deepModelExpanded = false },
                        ) {
                            modelOptions.forEach { option ->
                                DropdownMenuItem(
                                    text = {
                                        Column {
                                            Text(option.modelName)
                                            Text(
                                                text = option.providerLabel,
                                                style = MaterialTheme.typography.bodySmall,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                            )
                                        }
                                    },
                                    onClick = {
                                        deepModelExpanded = false
                                        viewModel.selectDeepModel(option)
                                    },
                                )
                            }
                        }
                    }

                    Button(onClick = viewModel::saveLlmSettings, enabled = !uiState.isSaving) {
                        Icon(Icons.Default.Save, contentDescription = null)
                        Text("保存模型配置")
                    }
                }
            }

            item {
                SectionCard(
                    title = "新增自定义模型",
                    subtitle = "如果常用模型不在下拉列表里，可以手动补充。新增后会进入模型下拉选项。",
                ) {
                    OutlinedTextField(
                        value = uiState.customModelDraft.providerName,
                        onValueChange = { viewModel.updateCustomModelDraft(providerName = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("厂商名称") },
                        placeholder = { Text("例如：内部网关 / 企业代理") },
                    )
                    OutlinedTextField(
                        value = uiState.customModelDraft.baseUrl,
                        onValueChange = { viewModel.updateCustomModelDraft(baseUrl = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("模型地址") },
                        placeholder = { Text("请输入完整兼容地址") },
                    )
                    OutlinedTextField(
                        value = uiState.customModelDraft.modelName,
                        onValueChange = { viewModel.updateCustomModelDraft(modelName = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("模型名称") },
                        placeholder = { Text("例如：my-company-chat") },
                    )
                    Button(onClick = viewModel::addCustomModel, enabled = !uiState.isSaving) {
                        Text("加入模型库")
                    }

                    if (uiState.customModels.isEmpty()) {
                        Text(
                            text = "当前还没有自定义模型。",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            uiState.customModels.forEach { custom ->
                                CustomModelRow(
                                    model = custom,
                                    onRemove = { viewModel.removeCustomModel(custom.stableId) },
                                )
                            }
                        }
                    }
                }
            }

            item {
                uiState.successMessage?.let {
                    Text(text = it, color = BrandBlue, style = MaterialTheme.typography.bodySmall)
                }
                uiState.errorMessage?.let {
                    Text(text = it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                }
            }

            item {
                SectionCard(
                    title = "提示词摘要",
                    subtitle = "手机端保留后台提示词内容，方便快速排查回复异常。",
                ) {}
            }

            items(uiState.prompts.toList(), key = { it.first }) { (name, content) ->
                SectionCard(
                    title = promptLabel(name),
                    subtitle = content.take(120).ifBlank { "当前模板为空" },
                ) {
                    LabeledValue("模板名", name)
                    LabeledValue("长度", "${content.length} 字")
                }
            }
        }
    }
}

@Composable
private fun CustomModelRow(
    model: CustomModelPreset,
    onRemove: () -> Unit,
) {
    SectionCard(
        title = model.modelName,
        subtitle = model.providerName.ifBlank { "自定义模型" },
    ) {
        Text(
            text = model.baseUrl,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
        )
        TextButton(onClick = onRemove) {
            Text("移除")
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

private fun promptLabel(name: String): String {
    return when (name) {
        "fast_reply" -> "快速回复"
        "tech_reply" -> "技术咨询"
        "negotiate" -> "议价话术"
        "complaint" -> "投诉安抚"
        "classify" -> "意图分类"
        else -> name
    }
}
