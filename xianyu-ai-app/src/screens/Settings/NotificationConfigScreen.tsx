import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, ScrollView } from 'react-native';
import { Card, Switch, List, Divider, Button } from 'react-native-paper';
import client from '../../api/client';

interface NotificationConfig {
  new_order: boolean;
  vip_message: boolean;
  negotiation_alert: boolean;
  low_stock: boolean;
  daily_summary: boolean;
  sound_enabled: boolean;
  vibration_enabled: boolean;
  quiet_hours_enabled: boolean;
  quiet_hours_start: string;
  quiet_hours_end: string;
  system_alert: boolean;
}

export default function NotificationConfigScreen() {
  const [config, setConfig] = useState<NotificationConfig>({
    new_order: true,
    vip_message: true,
    negotiation_alert: true,
    low_stock: true,
    daily_summary: true,
    sound_enabled: true,
    vibration_enabled: true,
    quiet_hours_enabled: false,
    quiet_hours_start: '23:00',
    quiet_hours_end: '08:00',
    system_alert: true,
  });
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    loadConfig();
  }, []);

  const loadConfig = async () => {
    try {
      const data = await client.get('/config/notification');
      setConfig(data);
    } catch (error) {
      console.error('加载通知配置失败', error);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await client.put('/config/notification', config);
      alert('保存成功');
    } catch (error) {
      console.error('保存配置失败', error);
      alert('保存失败');
    } finally {
      setSaving(false);
    }
  };

  return (
    <ScrollView
      style={styles.container}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="on-drag"
    >
      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>通知方式</Text>
          <Divider style={styles.divider} />
          
          <List.Item
            title="新订单通知"
            description="有新订单时提醒"
            left={(props) => <List.Icon {...props} icon="bell" />}
            right={() => (
              <Switch
                value={config.new_order}
                onValueChange={(value) => setConfig({ ...config, new_order: value })}
              />
            )}
          />
          
          <List.Item
            title="VIP 客户消息"
            description="VIP 客户发消息时提醒"
            left={(props) => <List.Icon {...props} icon="star-circle" />}
            right={() => (
              <Switch
                value={config.vip_message}
                onValueChange={(value) => setConfig({ ...config, vip_message: value })}
              />
            )}
          />
          <List.Item
            title="议价超限提醒"
            description="客户议价超过预设折扣时提醒"
            left={(props) => <List.Icon {...props} icon="cash-alert" />}
            right={() => (
              <Switch
                value={config.negotiation_alert}
                onValueChange={(value) => setConfig({ ...config, negotiation_alert: value })}
              />
            )}
          />
          <List.Item
            title="库存不足提醒"
            description="商品库存不足时提醒"
            left={(props) => <List.Icon {...props} icon="package-variant-closed-alert" />}
            right={() => (
              <Switch
                value={config.low_stock}
                onValueChange={(value) => setConfig({ ...config, low_stock: value })}
              />
            )}
          />
          <List.Item
            title="系统异常告警"
            description="系统出现异常时提醒"
            left={(props) => <List.Icon {...props} icon="alert-circle" />}
            right={() => (
              <Switch
                value={config.system_alert}
                onValueChange={(value) => setConfig({ ...config, system_alert: value })}
              />
            )}
          />
          <List.Item
            title="每日汇总"
            description="每日发送经营数据汇总"
            left={(props) => <List.Icon {...props} icon="calendar-text" />}
            right={() => (
              <Switch
                value={config.daily_summary}
                onValueChange={(value) => setConfig({ ...config, daily_summary: value })}
              />
            )}
          />
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>免打扰时段</Text>
          <Divider style={styles.divider} />
          
          <List.Item
            title="启用免打扰"
            description="在指定时段静音"
            left={(props) => <List.Icon {...props} icon="moon-waning-crescent" />}
            right={() => (
              <Switch
                value={config.quiet_hours_enabled}
                onValueChange={(value) => setConfig({ ...config, quiet_hours_enabled: value })}
              />
            )}
          />
          
          {config.quiet_hours_enabled && (
            <View style={styles.timeRange}>
              <Text style={styles.timeText}>
                {config.quiet_hours_start} - {config.quiet_hours_end}
              </Text>
              <Text style={styles.hint}>免打扰时段内不会收到声音提醒</Text>
            </View>
          )}
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>通知类型</Text>
          <Divider style={styles.divider} />
          
          <List.Item
            title="声音提醒"
            description="播放提示音"
            left={(props) => <List.Icon {...props} icon="volume-high" />}
            right={() => (
              <Switch
                value={config.sound_enabled}
                onValueChange={(value) => setConfig({ ...config, sound_enabled: value })}
              />
            )}
          />
          
          <List.Item
            title="震动提醒"
            description="使用震动提醒新事件"
            left={(props) => <List.Icon {...props} icon="vibrate" />}
            right={() => (
              <Switch
                value={config.vibration_enabled}
                onValueChange={(value) => setConfig({ ...config, vibration_enabled: value })}
              />
            )}
          />
        </Card.Content>
      </Card>

      <View style={styles.actions}>
        <Button
          mode="contained"
          onPress={handleSave}
          loading={saving}
          style={styles.saveButton}
        >
          保存配置
        </Button>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f5f5f5' },
  card: { margin: 16, marginBottom: 0, marginTop: 16, borderRadius: 12 },
  sectionTitle: { fontSize: 18, fontWeight: 'bold', marginBottom: 8 },
  divider: { marginBottom: 8 },
  timeRange: { padding: 16, backgroundColor: '#f0f0f0', borderRadius: 8, marginTop: 8 },
  timeText: { fontSize: 18, fontWeight: 'bold', textAlign: 'center', marginBottom: 4 },
  hint: { fontSize: 12, color: '#999', textAlign: 'center' },
  actions: { padding: 16 },
  saveButton: { borderRadius: 8 },
});
