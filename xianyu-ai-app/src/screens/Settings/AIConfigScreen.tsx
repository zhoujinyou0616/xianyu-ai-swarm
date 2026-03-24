import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Button, Card, Divider, List, Switch, TextInput } from 'react-native-paper';
import client from '../../api/client';
import {
  BUSINESS_PRESETS,
  getBusinessPreset,
  PresetNegotiationConfig,
} from '../../constants/businessPresets';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface AIConfig {
  auto_reply: boolean;
  business_preset: string;
  business_scene_name: string;
  business_scene_description: string;
  model: string;
  model_identifier: string;
  model_base_url: string;
  max_discount: number;
  temperature: number;
  response_style: string;
  response_delay: number;
  api_key: string;
  max_tokens: number;
  context_rounds: number;
  seller_signature: string;
  seller_style_summary: string;
  seller_style_examples: string[];
  shipping_commitment: string;
  service_commitment: string;
  manual_review_refund: boolean;
  manual_review_quality: boolean;
  manual_review_abuse: boolean;
}

const responseStyleOptions = [
  { value: 'formal', label: '专业成交' },
  { value: 'friendly', label: '亲切自然' },
  { value: 'casual', label: '简洁高效' },
];

const responseDelayOptions = [
  { value: 2, label: '尽快回复' },
  { value: 30, label: '30 秒' },
  { value: 120, label: '2 分钟' },
];

const modelOptions = [
  {
    value: 'qwen-flash',
    label: '通义千问 Flash',
    description: '阿里云百炼，适合低时延客服回复',
  },
  {
    value: 'Doubao-1.5-lite-32k',
    label: '豆包 1.5 Lite',
    description: '火山引擎，支持对话和函数调用',
  },
];

export default function AIConfigScreen() {
  const [config, setConfig] = useState<AIConfig>({
    auto_reply: true,
    business_preset: 'digital_3c',
    business_scene_name: '数码 3C',
    business_scene_description: '适合手机、电脑、耳机等高客单价商品，重视验货与成交效率。',
    model: 'qwen-flash',
    model_identifier: '',
    model_base_url: '',
    max_discount: 15,
    temperature: 0.7,
    response_style: 'friendly',
    response_delay: 2,
    api_key: '',
    max_tokens: 500,
    context_rounds: 5,
    seller_signature: '闲鱼卖家',
    seller_style_summary: '回复直接、可信、有成交感，不装专家，不说空话。',
    seller_style_examples: [
      '亲，这台成色不错，功能都正常，诚心要的话我帮你再看看空间。',
      '可以验货，没问题再收，放心拍就行。',
    ],
    shipping_commitment: '24 小时内发货',
    service_commitment: '支持验货，默认包邮',
    manual_review_refund: true,
    manual_review_quality: true,
    manual_review_abuse: true,
  });
  const [saving, setSaving] = useState(false);
  const [pendingNegotiationPreset, setPendingNegotiationPreset] =
    useState<PresetNegotiationConfig | null>(null);

  useEffect(() => {
    loadConfig();
  }, []);

  const loadConfig = async () => {
    try {
      const data = await client.get<Partial<AIConfig>>('/config/ai');
      setConfig((current) => ({
        ...current,
        ...data,
        max_discount:
          typeof data.max_discount === 'number'
            ? data.max_discount <= 1
              ? data.max_discount * 100
              : data.max_discount
            : current.max_discount,
        response_delay:
          typeof data.response_delay === 'number' ? data.response_delay : current.response_delay,
        seller_style_examples: Array.isArray(data.seller_style_examples)
          ? data.seller_style_examples
          : current.seller_style_examples,
      }));
    } catch (error) {
      console.error('加载 AI 配置失败', error);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await client.put('/config/ai', {
        ...config,
        seller_style_examples: config.seller_style_examples.filter((item) => item.trim()),
        max_discount: config.max_discount > 1 ? config.max_discount / 100 : config.max_discount,
      });
      if (pendingNegotiationPreset) {
        await client.put('/config/negotiation', pendingNegotiationPreset);
        setPendingNegotiationPreset(null);
      }
      Alert.alert('保存成功', '商家端 AI 回复配置已更新');
    } catch (error) {
      console.error('保存 AI 配置失败', error);
      Alert.alert('保存失败', '请稍后重试');
    } finally {
      setSaving(false);
    }
  };

  const applyPreset = (presetKey: string) => {
    const preset = getBusinessPreset(presetKey);
    setConfig((current) => ({
      ...current,
      ...preset.ai,
      business_scene_name: preset.name,
      business_scene_description: preset.description,
      max_discount: Math.max(
        preset.negotiation.vip_discount,
        preset.negotiation.regular_discount,
        preset.negotiation.new_discount
      ),
    }));
    setPendingNegotiationPreset(preset.negotiation);
  };

  const currentPreset = BUSINESS_PRESETS.find((preset) => preset.key === config.business_preset) ?? null;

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
            一键套用商家常用配置，保存时会同步更新 AI 回复和议价策略。
          </Text>
          <View style={styles.presetRow}>
            {BUSINESS_PRESETS.map((preset) => (
              <Button
                key={preset.key}
                mode={config.business_preset === preset.key ? 'contained' : 'outlined'}
                onPress={() => applyPreset(preset.key)}
                style={styles.presetButton}
              >
                {preset.name}
              </Button>
            ))}
          </View>
          <TextInput
            mode="outlined"
            label="自定义场景名称"
            value={config.business_scene_name}
            onChangeText={(value) =>
              setConfig((current) => ({
                ...current,
                business_preset: value.trim() ? `custom:${value.trim()}` : 'custom',
                business_scene_name: value,
              }))
            }
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="场景说明"
            value={config.business_scene_description}
            onChangeText={(value) =>
              setConfig((current) => ({ ...current, business_scene_description: value }))
            }
            multiline
            style={styles.input}
          />
          <Text style={styles.presetDescription}>
            {currentPreset?.description || '可以新增自己的行业场景，例如摄影器材、潮玩手办、本地面交等。'}
          </Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>回复模式</Text>
          <Divider style={styles.divider} />
          <List.Item
            title="开启 AI 自动回复"
            description="普通咨询自动处理，复杂问题按规则转人工"
            left={(props) => <List.Icon {...props} icon="robot" />}
            right={() => (
              <Switch
                value={config.auto_reply}
                onValueChange={(value) => setConfig((current) => ({ ...current, auto_reply: value }))}
              />
            )}
          />
          <Text style={styles.helperText}>
            当前最大自动议价幅度为 {config.max_discount}%，详细折扣规则请到“议价策略”页面设置。
          </Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>商家回复风格</Text>
          <Divider style={styles.divider} />
          <Text style={styles.fieldLabel}>回复口吻</Text>
          <View style={styles.optionRow}>
            {responseStyleOptions.map((option) => (
              <Button
                key={option.value}
                mode={config.response_style === option.value ? 'contained' : 'outlined'}
                onPress={() =>
                  setConfig((current) => ({ ...current, response_style: option.value }))
                }
                style={styles.optionButton}
              >
                {option.label}
              </Button>
            ))}
          </View>

          <Text style={styles.fieldLabel}>响应速度</Text>
          <View style={styles.optionRow}>
            {responseDelayOptions.map((option) => (
              <Button
                key={option.value}
                mode={config.response_delay === option.value ? 'contained' : 'outlined'}
                onPress={() =>
                  setConfig((current) => ({ ...current, response_delay: option.value }))
                }
                style={styles.optionButton}
              >
                {option.label}
              </Button>
            ))}
          </View>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>店铺承诺</Text>
          <Divider style={styles.divider} />
          <TextInput
            mode="outlined"
            label="商家落款"
            value={config.seller_signature}
            onChangeText={(value) => setConfig((current) => ({ ...current, seller_signature: value }))}
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="发货承诺"
            value={config.shipping_commitment}
            onChangeText={(value) =>
              setConfig((current) => ({ ...current, shipping_commitment: value }))
            }
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="服务承诺"
            value={config.service_commitment}
            onChangeText={(value) =>
              setConfig((current) => ({ ...current, service_commitment: value }))
            }
            style={styles.input}
          />
          <Text style={styles.helperText}>
            AI 在回复发货、正品、验货、售后等问题时会自动带上这些信息。
          </Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>卖家风格记忆</Text>
          <Divider style={styles.divider} />
          <TextInput
            mode="outlined"
            label="风格总结"
            value={config.seller_style_summary}
            onChangeText={(value) =>
              setConfig((current) => ({ ...current, seller_style_summary: value }))
            }
            multiline
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="示例回复（每行一条）"
            value={config.seller_style_examples.join('\n')}
            onChangeText={(value) =>
              setConfig((current) => ({
                ...current,
                seller_style_examples: value
                  .split('\n')
                  .map((item) => item.trim())
                  .filter(Boolean),
              }))
            }
            multiline
            numberOfLines={4}
            style={styles.input}
          />
          <Text style={styles.helperText}>
            商家可以把自己常用的话术写进去，系统会在 AI 回复和商家 Copilot 中尽量模仿这种节奏。
          </Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>转人工规则</Text>
          <Divider style={styles.divider} />
          <List.Item
            title="退款/退货问题转人工"
            description="售后争议不自动发送回复"
            left={(props) => <List.Icon {...props} icon="cash-refund" />}
            right={() => (
              <Switch
                value={config.manual_review_refund}
                onValueChange={(value) =>
                  setConfig((current) => ({ ...current, manual_review_refund: value }))
                }
              />
            )}
          />
          <List.Item
            title="真假/质量问题转人工"
            description="质量、瑕疵、验货类消息优先人工确认"
            left={(props) => <List.Icon {...props} icon="shield-check" />}
            right={() => (
              <Switch
                value={config.manual_review_quality}
                onValueChange={(value) =>
                  setConfig((current) => ({ ...current, manual_review_quality: value }))
                }
              />
            )}
          />
          <List.Item
            title="投诉/风险消息转人工"
            description="差评、辱骂、举报类消息不自动发送"
            left={(props) => <List.Icon {...props} icon="alert-circle" />}
            right={() => (
              <Switch
                value={config.manual_review_abuse}
                onValueChange={(value) =>
                  setConfig((current) => ({ ...current, manual_review_abuse: value }))
                }
              />
            )}
          />
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>高级设置</Text>
          <Divider style={styles.divider} />
          <Text style={styles.fieldLabel}>AI 模型</Text>
          <View style={styles.modelList}>
            {modelOptions.map((model) => (
              <Button
                key={model.value}
                mode={config.model === model.value ? 'contained' : 'outlined'}
                onPress={() => setConfig((current) => ({ ...current, model: model.value }))}
                style={styles.modelButton}
              >
                {model.label}
              </Button>
            ))}
          </View>
          <Text style={styles.helperText}>
            当前预设两种国内快模型：
            {modelOptions.map((model) => `${model.label}（${model.description}）`).join('；')}
          </Text>
          <TextInput
            mode="outlined"
            label="API Key"
            value={config.api_key}
            onChangeText={(value) => setConfig((current) => ({ ...current, api_key: value }))}
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="模型标识 / Endpoint ID"
            value={config.model_identifier}
            onChangeText={(value) =>
              setConfig((current) => ({ ...current, model_identifier: value }))
            }
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="模型服务地址（可选）"
            value={config.model_base_url}
            onChangeText={(value) =>
              setConfig((current) => ({ ...current, model_base_url: value }))
            }
            autoCapitalize="none"
            autoCorrect={false}
            style={styles.input}
          />
          <View style={styles.inlineFields}>
            <TextInput
              mode="outlined"
              label="最大 Token"
              value={String(config.max_tokens)}
              onChangeText={(value) =>
                setConfig((current) => ({
                  ...current,
                  max_tokens: Number(value) || current.max_tokens,
                }))
              }
              keyboardType="numeric"
              style={[styles.input, styles.inlineInput]}
            />
            <TextInput
              mode="outlined"
              label="上下文轮数"
              value={String(config.context_rounds)}
              onChangeText={(value) =>
                setConfig((current) => ({
                  ...current,
                  context_rounds: Number(value) || current.context_rounds,
                }))
              }
              keyboardType="numeric"
              style={[styles.input, styles.inlineInput]}
            />
          </View>
        </Card.Content>
      </Card>

      <Button mode="contained" onPress={handleSave} loading={saving} style={styles.saveButton}>
        保存 AI 回复配置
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
  fieldLabel: { fontSize: 14, fontWeight: '700', color: xianyuColors.text, marginBottom: 10 },
  optionRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 16 },
  optionButton: { borderRadius: 8 },
  presetRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 12, marginBottom: 12 },
  presetButton: { borderRadius: 8 },
  presetDescription: { fontSize: 13, color: xianyuColors.textMuted, lineHeight: 20 },
  modelList: { gap: 8, marginBottom: 12 },
  modelButton: { borderRadius: 8 },
  helperText: { fontSize: 12, color: xianyuColors.textMuted, lineHeight: 18, marginTop: 4 },
  input: { backgroundColor: '#fff', marginBottom: 12 },
  inlineFields: { flexDirection: 'row', gap: 12 },
  inlineInput: { flex: 1 },
  saveButton: { borderRadius: 14, marginTop: 8, backgroundColor: xianyuColors.primaryDeep },
});
