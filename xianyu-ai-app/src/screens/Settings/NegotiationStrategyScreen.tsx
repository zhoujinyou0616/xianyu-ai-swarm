import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Button, Card, Divider, List, Switch, TextInput } from 'react-native-paper';
import client from '../../api/client';
import { BUSINESS_PRESETS, getBusinessPreset } from '../../constants/businessPresets';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface NegotiationConfig {
  enabled: boolean;
  vip_discount: number;
  regular_discount: number;
  new_discount: number;
  max_rounds: number;
  min_amount: number;
  low_price_action: string;
}

const lowPriceActions = [
  { value: 'manual_review', label: '转人工确认' },
  { value: 'stop', label: '直接停止议价' },
  { value: 'lowest_offer', label: '给出最低价' },
];

export default function NegotiationStrategyScreen() {
  const [presetKey, setPresetKey] = useState('digital_3c');
  const [config, setConfig] = useState<NegotiationConfig>({
    enabled: true,
    vip_discount: 15,
    regular_discount: 10,
    new_discount: 5,
    max_rounds: 3,
    min_amount: 50,
    low_price_action: 'manual_review',
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    loadConfig();
  }, []);

  const loadConfig = async () => {
    try {
      const [negotiationData, aiData] = await Promise.all([
        client.get<Partial<NegotiationConfig>>('/config/negotiation'),
        client.get<{ business_preset?: string }>('/config/ai'),
      ]);
      setConfig((current) => ({
        ...current,
        ...negotiationData,
      }));
      setPresetKey(aiData.business_preset ?? 'digital_3c');
    } catch (error) {
      console.error('加载议价策略失败', error);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await client.put('/config/negotiation', config);
      await client.put('/config/ai', { business_preset: presetKey });
      Alert.alert('保存成功', '议价策略已同步到商家端配置');
    } catch (error) {
      console.error('保存议价策略失败', error);
      Alert.alert('保存失败', '请稍后重试');
    } finally {
      setSaving(false);
    }
  };

  const updateNumberField = (
    field: 'vip_discount' | 'regular_discount' | 'new_discount' | 'max_rounds' | 'min_amount',
    value: string
  ) => {
    const nextValue = Number(value);
    if (Number.isNaN(nextValue)) {
      return;
    }

    setConfig((current) => ({
      ...current,
      [field]: nextValue,
    }));
  };

  const applyPreset = (nextPresetKey: string) => {
    const preset = getBusinessPreset(nextPresetKey);
    setPresetKey(nextPresetKey);
    setConfig((current) => ({
      ...current,
      ...preset.negotiation,
    }));
  };

  const currentPreset = getBusinessPreset(presetKey);

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="on-drag"
    >
      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>行业预设</Text>
          <Divider style={styles.divider} />
          <Text style={styles.helperText}>
            当前预设会同步影响议价折扣、轮次和触底处理方式。
          </Text>
          <View style={styles.optionRow}>
            {BUSINESS_PRESETS.map((preset) => (
              <Button
                key={preset.key}
                mode={presetKey === preset.key ? 'contained' : 'outlined'}
                onPress={() => applyPreset(preset.key)}
                style={styles.optionButton}
              >
                {preset.name}
              </Button>
            ))}
          </View>
          <Text style={styles.helperText}>{currentPreset.description}</Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>自动议价</Text>
          <Divider style={styles.divider} />
          <List.Item
            title="允许 AI 自动议价"
            description="仅在商家设定的边界内自动谈价"
            left={(props) => <List.Icon {...props} icon="cash-multiple" />}
            right={() => (
              <Switch
                value={config.enabled}
                onValueChange={(value) => setConfig((current) => ({ ...current, enabled: value }))}
              />
            )}
          />
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>客户分层折扣</Text>
          <Divider style={styles.divider} />
          <TextInput
            mode="outlined"
            label="VIP 客户最高折扣 (%)"
            value={String(config.vip_discount)}
            onChangeText={(value) => updateNumberField('vip_discount', value)}
            keyboardType="numeric"
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="老客户最高折扣 (%)"
            value={String(config.regular_discount)}
            onChangeText={(value) => updateNumberField('regular_discount', value)}
            keyboardType="numeric"
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="新客户最高折扣 (%)"
            value={String(config.new_discount)}
            onChangeText={(value) => updateNumberField('new_discount', value)}
            keyboardType="numeric"
            style={styles.input}
          />
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>议价边界</Text>
          <Divider style={styles.divider} />
          <View style={styles.inlineFields}>
            <TextInput
              mode="outlined"
              label="最大轮次"
              value={String(config.max_rounds)}
              onChangeText={(value) => updateNumberField('max_rounds', value)}
              keyboardType="numeric"
              style={[styles.input, styles.inlineInput]}
            />
            <TextInput
              mode="outlined"
              label="最小让价金额"
              value={String(config.min_amount)}
              onChangeText={(value) => updateNumberField('min_amount', value)}
              keyboardType="numeric"
              style={[styles.input, styles.inlineInput]}
            />
          </View>

          <Text style={styles.fieldLabel}>触底后的处理方式</Text>
          <View style={styles.optionRow}>
            {lowPriceActions.map((option) => (
              <Button
                key={option.value}
                mode={config.low_price_action === option.value ? 'contained' : 'outlined'}
                onPress={() =>
                  setConfig((current) => ({ ...current, low_price_action: option.value }))
                }
                style={styles.optionButton}
              >
                {option.label}
              </Button>
            ))}
          </View>
        </Card.Content>
      </Card>

      <Button mode="contained" onPress={handleSave} loading={saving} style={styles.saveButton}>
        保存议价策略
      </Button>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  card: {
    marginBottom: 16,
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  sectionTitle: { fontSize: 18, fontWeight: '900', color: xianyuColors.text },
  divider: { marginVertical: 12 },
  input: { backgroundColor: '#fff', marginBottom: 12 },
  inlineFields: { flexDirection: 'row', gap: 12 },
  inlineInput: { flex: 1 },
  fieldLabel: { fontSize: 14, fontWeight: '700', color: xianyuColors.text, marginBottom: 10 },
  optionRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  optionButton: { borderRadius: 8 },
  helperText: { fontSize: 12, color: xianyuColors.textMuted, lineHeight: 18, marginBottom: 10 },
  saveButton: { borderRadius: 14, marginTop: 8, backgroundColor: xianyuColors.primaryDeep },
});
