import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, View } from 'react-native';
import * as Clipboard from '@react-native-clipboard/clipboard';
import { Button, Card, Chip, Divider, TextInput } from 'react-native-paper';
import client from '../../api/client';
import { useSession } from '../../context/SessionContext';
import { deriveServerOrigin } from '../../lib/selfHostStorage';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface BrowserAgentTask {
  id: string;
  task_type: string;
  status: string;
  error?: string | null;
  result?: Record<string, any>;
  created_at?: string | null;
  completed_at?: string | null;
}

interface BrowserAgentDevice {
  id: string;
  label?: string | null;
  pair_code?: string | null;
  pair_code_expires_at?: string | null;
  status: string;
  platform?: string | null;
  app_version?: string | null;
  current_url?: string | null;
  page_title?: string | null;
  login_state?: string | null;
  last_error?: string | null;
  screenshot_path?: string | null;
  paired_at?: string | null;
  last_seen_at?: string | null;
  pending_tasks?: number;
  recent_tasks?: BrowserAgentTask[];
}

const quickTaskPresets = [
  { key: 'open_goofish_im', label: '打开闲鱼消息页' },
  { key: 'check_login_state', label: '检查登录状态' },
  { key: 'sync_recent_messages', label: '立即同步消息' },
  { key: 'capture_snapshot', label: '请求截图' },
] as const;

export default function BrowserAgentScreen() {
  const { apiBaseUrl } = useSession();
  const [devices, setDevices] = useState<BrowserAgentDevice[]>([]);
  const [loading, setLoading] = useState(true);
  const [creatingCode, setCreatingCode] = useState(false);
  const [triggeringTaskId, setTriggeringTaskId] = useState<string | null>(null);
  const [deviceLabel, setDeviceLabel] = useState('商家电脑浏览器');

  useEffect(() => {
    loadDevices();
  }, []);

  const loadDevices = async () => {
    setLoading(true);
    try {
      const response = await client.get<{ devices: BrowserAgentDevice[] }>('/browser-agents/devices');
      setDevices(response.devices ?? []);
    } catch (error) {
      console.error('加载浏览器执行器失败', error);
      Alert.alert('加载失败', '浏览器执行器列表加载失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  };

  const handleCreatePairing = async () => {
    setCreatingCode(true);
    try {
      await client.post('/browser-agents/pairings', {
        label: deviceLabel.trim() || undefined,
      });
      await loadDevices();
      Alert.alert('配对码已生成', '请在商家电脑上运行浏览器执行器脚本，并输入页面中显示的 6 位配对码。');
    } catch (error: any) {
      Alert.alert('生成失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setCreatingCode(false);
    }
  };

  const handleQuickTask = async (deviceId: string, taskType: string, payload?: Record<string, any>) => {
    setTriggeringTaskId(`${deviceId}:${taskType}`);
    try {
      await client.post(`/browser-agents/devices/${deviceId}/tasks`, {
        task_type: taskType,
        payload: payload ?? {},
      });
      await loadDevices();
      Alert.alert('任务已下发', '浏览器执行器会在下一次轮询时执行该动作。');
    } catch (error: any) {
      Alert.alert('下发失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setTriggeringTaskId(null);
    }
  };

  const handleCopyCommand = async (command: string) => {
    try {
      await Clipboard.setStringAsync(command);
      Alert.alert('复制成功', '命令已复制到剪切板，可以直接在电脑终端粘贴执行');
    } catch (error) {
      Alert.alert('复制失败', '无法复制到剪切板，请手动复制');
    }
  };

  const handleCopyPairCode = async (pairCode: string) => {
    try {
      await Clipboard.setStringAsync(pairCode);
      Alert.alert('复制成功', `配对码 ${pairCode} 已复制到剪切板`);
    } catch (error) {
      Alert.alert('复制失败', '无法复制到剪切板，请手动复制');
    }
  };

  const pairingDevice = devices.find((device) => device.status === 'pairing');
  const serverOrigin = apiBaseUrl ? deriveServerOrigin(apiBaseUrl) : 'http://你的服务器:13000';

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="on-drag"
    >
      <Card style={styles.heroCard}>
        <Card.Content>
          <Text style={styles.heroTitle}>浏览器执行器</Text>
          <Text style={styles.heroText}>
            手机端负责下任务，商家电脑上的浏览器负责真实登录和执行。这样不需要在服务器重放 Cookie，更接近真实操作路径。
          </Text>
          <Text style={styles.heroHint}>
            绑定成功后，执行器会自动同步最近会话；你也可以点“立即同步消息”立刻把最新消息拉到手机端。
          </Text>
          <TextInput
            mode="outlined"
            label="设备名称"
            value={deviceLabel}
            onChangeText={setDeviceLabel}
            style={styles.input}
          />
          <Button
            mode="contained"
            onPress={handleCreatePairing}
            loading={creatingCode}
            disabled={creatingCode}
            buttonColor={xianyuColors.primaryDeep}
          >
            生成配对码
          </Button>
        </Card.Content>
      </Card>

      {pairingDevice ? (
        <Card style={styles.codeCard}>
          <Card.Content>
            <Text style={styles.sectionTitle}>当前配对码</Text>
            <View style={styles.pairCodeBox} onTouchEnd={() => handleCopyPairCode(pairingDevice.pair_code ?? '')}>
              <Text style={styles.codeText}>{pairingDevice.pair_code}</Text>
              <Text style={styles.clickHint}>📋 点击复制配对码</Text>
            </View>
            <Text style={styles.hintText}>
              在商家电脑上运行下面这条命令：
            </Text>
            <View style={styles.commandBox} onTouchEnd={() => handleCopyCommand(
              `python services/browser_agent/runner.py --api-base-url ${serverOrigin} --pair-code ${pairingDevice.pair_code}`
            )}>
              <Text style={styles.commandText}>
                {`python services/browser_agent/runner.py --api-base-url ${serverOrigin} --pair-code ${pairingDevice.pair_code}`}
              </Text>
              <Text style={styles.clickHint}>📋 点击复制命令</Text>
            </View>
            <Text style={styles.metaText}>
              配对有效期：{pairingDevice.pair_code_expires_at ?? '约 10 分钟'}
            </Text>
          </Card.Content>
        </Card>
      ) : null}

      <Card style={styles.stepsCard}>
        <Card.Content>
          <Text style={styles.sectionTitle}>推荐流程</Text>
          <Text style={styles.stepText}>1. 在手机端生成配对码。</Text>
          <Text style={styles.stepText}>2. 在商家电脑安装依赖并运行浏览器执行器脚本。</Text>
          <Text style={styles.stepText}>3. 电脑浏览器打开闲鱼消息页并手动登录。</Text>
          <Text style={styles.stepText}>4. 回到手机端查看设备在线状态，再下发打开消息页、检查登录、截图等任务。</Text>
        </Card.Content>
      </Card>

      <View style={styles.sectionHeader}>
        <Text style={styles.sectionTitle}>已绑定设备</Text>
        <Button compact onPress={loadDevices} loading={loading}>
          刷新
        </Button>
      </View>

      {devices.map((device) => (
        <Card key={device.id} style={styles.deviceCard}>
          <Card.Content>
            <View style={styles.deviceHeader}>
              <View style={{ flex: 1 }}>
                <Text style={styles.deviceTitle}>{device.label || '商家浏览器执行器'}</Text>
                <Text style={styles.deviceMeta}>
                  {device.platform || '未知平台'} · {device.app_version || '未上报版本'}
                </Text>
              </View>
              <Chip
                style={styles.statusChip}
                textStyle={styles.statusChipText}
              >
                {device.status}
              </Chip>
            </View>

            <View style={styles.infoRow}>
              <Text style={styles.infoLabel}>登录状态</Text>
              <Text style={styles.infoValue}>{device.login_state || 'unknown'}</Text>
            </View>
            <View style={styles.infoRow}>
              <Text style={styles.infoLabel}>当前页面</Text>
              <Text style={styles.infoValue}>{device.current_url || device.page_title || '尚未上报'}</Text>
            </View>
            <View style={styles.infoRow}>
              <Text style={styles.infoLabel}>最近心跳</Text>
              <Text style={styles.infoValue}>{device.last_seen_at || '暂无'}</Text>
            </View>
            {device.last_error ? (
              <Text style={styles.errorText}>最近错误：{device.last_error}</Text>
            ) : null}

            <View style={styles.actionsRow}>
              {quickTaskPresets.map((task) => (
                <Button
                  key={task.key}
                  mode="outlined"
                  compact
                  style={styles.taskButton}
                  loading={triggeringTaskId === `${device.id}:${task.key}`}
                  onPress={() => handleQuickTask(device.id, task.key)}
                >
                  {task.label}
                </Button>
              ))}
            </View>

            {device.recent_tasks?.length ? (
              <>
                <Divider style={styles.divider} />
                <Text style={styles.taskTitle}>最近任务</Text>
                {device.recent_tasks.map((task) => (
                  <View key={task.id} style={styles.taskRow}>
                    <Text style={styles.taskName}>{task.task_type}</Text>
                    <Text style={styles.taskStatus}>{task.status}</Text>
                  </View>
                ))}
              </>
            ) : null}
          </Card.Content>
        </Card>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  heroCard: {
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    marginBottom: 14,
    ...xianyuShadow,
  },
  heroTitle: { fontSize: 24, fontWeight: '900', color: xianyuColors.text },
  heroText: { marginTop: 8, color: xianyuColors.textMuted, lineHeight: 20 },
  heroHint: { marginTop: 10, color: xianyuColors.primaryDeep, lineHeight: 20, fontWeight: '700' },
  input: { marginTop: 16, marginBottom: 12, backgroundColor: xianyuColors.surface },
  codeCard: {
    borderRadius: 24,
    backgroundColor: '#FFF8E8',
    borderWidth: 1,
    borderColor: '#F4D9A6',
    marginBottom: 14,
    ...xianyuShadow,
  },
  stepsCard: {
    borderRadius: 24,
    backgroundColor: xianyuColors.surface,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    marginBottom: 14,
  },
  sectionHeader: {
    marginTop: 4,
    marginBottom: 8,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  sectionTitle: { fontSize: 16, fontWeight: '900', color: xianyuColors.text },
  codeText: {
    marginTop: 10,
    fontSize: 32,
    fontWeight: '900',
    letterSpacing: 6,
    color: xianyuColors.primaryDeep,
  },
  pairCodeBox: {
    marginTop: 10,
    padding: 16,
    borderRadius: 16,
    backgroundColor: '#FFF8E8',
    borderWidth: 2,
    borderColor: '#F4D9A6',
    borderStyle: 'dashed',
    alignItems: 'center',
  },
  hintText: { marginTop: 14, color: xianyuColors.textMuted },
  commandBox: {
    marginTop: 10,
    padding: 12,
    borderRadius: 16,
    backgroundColor: '#2B2116',
    borderWidth: 2,
    borderColor: '#F4D9A6',
    borderStyle: 'dashed',
  },
  commandText: { color: '#FFF3DC', fontSize: 12, lineHeight: 18 },
  clickHint: {
    color: '#F4D9A6',
    fontSize: 11,
    marginTop: 8,
    textAlign: 'center',
    fontWeight: '700',
  },
  metaText: { marginTop: 10, color: xianyuColors.textMuted, fontSize: 12 },
  stepText: { marginTop: 8, color: xianyuColors.textMuted, lineHeight: 20 },
  deviceCard: {
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    marginBottom: 14,
    ...xianyuShadow,
  },
  deviceHeader: { flexDirection: 'row', alignItems: 'center', marginBottom: 12 },
  deviceTitle: { fontSize: 18, fontWeight: '900', color: xianyuColors.text },
  deviceMeta: { marginTop: 4, color: xianyuColors.textMuted, fontSize: 12 },
  statusChip: { backgroundColor: xianyuColors.primaryWash },
  statusChipText: { color: xianyuColors.primaryDeep, fontWeight: '700' },
  infoRow: { marginBottom: 8 },
  infoLabel: { fontSize: 12, color: xianyuColors.textMuted, marginBottom: 4 },
  infoValue: { fontSize: 14, color: xianyuColors.text, fontWeight: '600' },
  errorText: { color: xianyuColors.danger, marginTop: 4 },
  actionsRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 12 },
  taskButton: { borderRadius: 14 },
  divider: { marginTop: 14, marginBottom: 10, backgroundColor: '#F0E1C1' },
  taskTitle: { fontWeight: '800', color: xianyuColors.text, marginBottom: 6 },
  taskRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 6,
  },
  taskName: { color: xianyuColors.text },
  taskStatus: { color: xianyuColors.textMuted, fontWeight: '700' },
});
