package com.zeelin.xianyu.ui.screens

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ExpandLess
import androidx.compose.material.icons.filled.ExpandMore
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Save
import androidx.compose.material3.AssistChip
import androidx.compose.material3.AssistChipDefaults
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExposedDropdownMenuBox
import androidx.compose.material3.ExposedDropdownMenuDefaults
import androidx.compose.material3.Divider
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.platform.LocalFocusManager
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

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("AI 回复配置", fontWeight = FontWeight.Bold)
                        Text(
                            text = "手机端只保留与账号、回复模式和模型配置直接相关的设置。",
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
            // ── 账号管理 ──
            item {
                SectionCard(
                    title = "管理账号",
                    subtitle = "切换当前店铺后，下面的回复模式和模型配置会同步到对应账号。",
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

            // ── 当前账号 ──
            item {
                SectionCard(
                    title = "当前账号",
                    subtitle = "这里仅保留与 AI 回复直接相关的账号展示信息。",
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
                }
            }

            // ── 自动回复模式 ──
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

            // ── 模型配置（合并：厂商 + 可编辑模型 + 自定义模型） ──
            item {
                SectionCard(
                    title = "模型配置",
                    subtitle = "选择厂商或直接输入模型名称，支持手动填写新上线的模型。",
                ) {
                    // 厂商选择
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
                        placeholder = { Text("选择厂商后自动填充，也支持手动修改") },
                    )
                    OutlinedTextField(
                        value = uiState.llmSettings.llm_api_key,
                        onValueChange = { viewModel.updateLlmDraft(apiKey = it) },
                        modifier = Modifier.fillMaxWidth(),
                        label = { Text("密钥") },
                        placeholder = { Text("请输入对应厂商的 API Key") },
                    )

                    // 可编辑的快速模型
                    EditableModelField(
                        value = uiState.llmSettings.llm_model_fast,
                        onValueChange = { viewModel.updateLlmDraft(fastModel = it) },
                        label = "快速模型",
                        placeholder = "输入或选择快速模型",
                        suggestions = modelOptions,
                        onSelect = { viewModel.selectFastModel(it) },
                    )

                    // 可编辑的深度模型
                    EditableModelField(
                        value = uiState.llmSettings.llm_model_deep,
                        onValueChange = { viewModel.updateLlmDraft(deepModel = it) },
                        label = "深度模型",
                        placeholder = "输入或选择深度模型",
                        suggestions = modelOptions,
                        onSelect = { viewModel.selectDeepModel(it) },
                    )

                    Button(onClick = viewModel::saveLlmSettings, enabled = !uiState.isSaving) {
                        Icon(Icons.Default.Save, contentDescription = null)
                        Text("保存模型配置")
                    }

                    // ── 自定义模型（可折叠子区域） ──
                    Divider(modifier = Modifier.padding(vertical = 8.dp))
                    var customExpanded by remember { mutableStateOf(false) }
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { customExpanded = !customExpanded },
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            "自定义模型",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold,
                        )
                        Icon(
                            if (customExpanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                        )
                    }
                    AnimatedVisibility(visible = customExpanded) {
                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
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
                }
            }

            // ── 状态消息 ──
            item {
                uiState.successMessage?.let {
                    Text(text = it, color = BrandBlue, style = MaterialTheme.typography.bodySmall)
                }
                uiState.errorMessage?.let {
                    Text(text = it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
                }
            }

            // ── 提示词管理（可折叠编辑） ──
            item {
                SectionCard(
                    title = "提示词管理",
                    subtitle = "点击展开编辑，保存后即时生效。",
                ) {}
            }

            items(uiState.prompts.toList(), key = { it.first }) { (name, content) ->
                val isExpanded = name in uiState.promptExpanded
                val editContent = uiState.promptEdits[name] ?: content

                SectionCard(title = promptLabel(name)) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { viewModel.togglePromptExpanded(name) },
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = if (isExpanded) "点击收起" else content.take(80).ifBlank { "点击展开编辑" },
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f),
                        )
                        Icon(
                            if (isExpanded) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp),
                        )
                    }

                    AnimatedVisibility(visible = isExpanded) {
                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            OutlinedTextField(
                                value = editContent,
                                onValueChange = { viewModel.updatePromptDraft(name, it) },
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .heightIn(min = 120.dp)
                                    .verticalScroll(rememberScrollState()),
                                label = { Text(promptLabel(name)) },
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    "${editContent.length} 字",
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                                Button(
                                    onClick = { viewModel.savePrompt(name) },
                                    enabled = uiState.promptSaving != name,
                                ) {
                                    if (uiState.promptSaving == name) {
                                        CircularProgressIndicator(
                                            modifier = Modifier.size(16.dp),
                                            strokeWidth = 2.dp,
                                        )
                                    }
                                    Text("保存")
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun EditableModelField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    placeholder: String,
    suggestions: List<ModelChoice>,
    onSelect: (ModelChoice) -> Unit,
    modifier: Modifier = Modifier,
) {
    var expanded by remember { mutableStateOf(false) }
    val focusManager = LocalFocusManager.current
    val filtered = suggestions.filter {
        value.isBlank() || it.modelName.contains(value, ignoreCase = true)
    }

    Box(modifier = modifier) {
        OutlinedTextField(
            value = value,
            onValueChange = {
                onValueChange(it)
                expanded = it.isNotEmpty() || suggestions.isNotEmpty()
            },
            modifier = Modifier
                .fillMaxWidth()
                .onFocusChanged { focusState ->
                    if (focusState.isFocused && suggestions.isNotEmpty()) {
                        expanded = true
                    }
                },
            label = { Text(label) },
            placeholder = { Text(placeholder) },
            singleLine = true,
        )
        if (expanded && filtered.isNotEmpty()) {
            androidx.compose.material3.DropdownMenu(
                expanded = expanded,
                onDismissRequest = { expanded = false },
                modifier = Modifier.fillMaxWidth(0.9f),
            ) {
                filtered.forEach { option ->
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
                            expanded = false
                            onSelect(option)
                            focusManager.clearFocus()
                        },
                    )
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
