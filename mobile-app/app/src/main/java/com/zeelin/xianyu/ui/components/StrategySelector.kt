package com.zeelin.xianyu.ui.components

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.zeelin.xianyu.data.model.Strategy

@Composable
fun StrategySelector(
    currentStrategy: Strategy.Type,
    onStrategySelected: (Strategy.Type) -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        Text(
            text = "选择策略",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold
        )

        Strategy.Type.values().forEach { type ->
            StrategyOption(
                type = type,
                selected = currentStrategy == type,
                onClick = { onStrategySelected(type) }
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun StrategyOption(
    type: Strategy.Type,
    selected: Boolean,
    onClick: () -> Unit
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        onClick = onClick,
        colors = CardDefaults.cardColors(
            containerColor = if (selected) {
                MaterialTheme.colorScheme.primaryContainer
            } else {
                MaterialTheme.colorScheme.surface
            }
        )
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(16.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text(
                    text = when (type) {
                        Strategy.Type.MILD -> "温和策略"
                        Strategy.Type.AGGRESSIVE -> "激进策略"
                        Strategy.Type.EXPERT -> "专家策略"
                    },
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
                Text(
                    text = when (type) {
                        Strategy.Type.MILD -> "适合初次买家，建立信任"
                        Strategy.Type.AGGRESSIVE -> "追求更高利润，可能降低成交率"
                        Strategy.Type.EXPERT -> "根据情况灵活应对，效果最佳"
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            RadioButton(
                selected = selected,
                onClick = onClick
            )
        }
    }
}
