import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Avatar, Button, Card, Chip, Divider, TextInput } from 'react-native-paper';
import client from '../../api/client';
import { useSession } from '../../context/SessionContext';
import { deriveServerOrigin } from '../../lib/selfHostStorage';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface UserProfile {
  username?: string;
  role?: string;
}

interface BindingState {
  bound: boolean;
  account: null | {
    id: string;
    xianyu_id: string;
    nickname?: string;
    status: string;
    health_score: number;
    last_active?: string | null;
    cookie_summary?: {
      stored: boolean;
      cookie_keys: string[];
      missing_keys: string[];
    };
  };
}

interface BindingValidationResult {
  ok: boolean;
  message: string;
  status?: string;
  health_score: number;
  missing_keys: string[];
  missing_recommended_keys?: string[];
  cookie_keys?: string[];
  upstream_api?: string | null;
  upstream_ret?: string[];
  upstream_status?: number | null;
  upstream_content_type?: string | null;
  upstream_excerpt?: string | null;
  request_context?: {
    origin?: string;
    referer?: string;
    mtop_base?: string;
    user_agent?: string;
  };
  profile?: {
    user_id?: string;
    main_user_id?: string;
    display_name?: string;
    display_nick?: string;
    resolved_xianyu_id?: string;
    resolved_nickname?: string;
  };
  sessions_preview?: Array<{
    session_id?: string;
    title?: string;
    unread?: number;
  }>;
  unread_total?: number;
}

interface GatewayStatus {
  enabled?: boolean;
  connected: boolean;
  live_active: boolean;
  live_mode: string;
  last_error?: string | null;
  last_sync_at?: string | null;
  last_signal_at?: string | null;
}

interface ActionFeedback {
  tone: 'success' | 'warning' | 'danger' | 'info';
  title: string;
  message: string;
}

const cookieGuideSteps = [
  {
    step: '1',
    title: '先在电脑浏览器登录闲鱼网页版',
    detail: '打开 https://www.goofish.com/ ，确认你已经登录自己的闲鱼账号。',
  },
  {
    step: '2',
    title: '按 F12 打开开发者工具',
    detail: '建议用 Chrome 或 Edge，在页面里按 F12，切到 Network 面板。',
  },
  {
    step: '3',
    title: '刷新页面并点开任意 goofish 请求',
    detail: '刷新后点一条发往 www.goofish.com 或 h5api.m.goofish.com 的请求。',
  },
  {
    step: '4',
    title: '复制 Request Headers 里的 Cookie',
    detail: '在请求头中找到 Cookie，复制整段内容，粘贴到下方输入框即可。',
  },
];

export default function AccountScreen() {
  const { apiBaseUrl, username, resetConnection } = useSession();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [binding, setBinding] = useState<BindingState | null>(null);
  const [gatewayStatus, setGatewayStatus] = useState<GatewayStatus | null>(null);
  const [xianyuId, setXianyuId] = useState('');
  const [nickname, setNickname] = useState('');
  const [cookie, setCookie] = useState('');
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [saving, setSaving] = useState(false);
  const [syncing, setSyncing] = useState(false);
  const [connectingGateway, setConnectingGateway] = useState(false);
  const [togglingLive, setTogglingLive] = useState(false);
  const [feedback, setFeedback] = useState<ActionFeedback | null>(null);
  const [lastValidation, setLastValidation] = useState<BindingValidationResult | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const buildValidationSummary = (result: BindingValidationResult) =>
    `${result.message}${
      result.profile?.resolved_xianyu_id ? `；识别账号：${result.profile.resolved_xianyu_id}` : ''
    }${result.profile?.resolved_nickname ? `；识别昵称：${result.profile.resolved_nickname}` : ''}${
      typeof result.unread_total === 'number' ? `；最近未读：${result.unread_total}` : ''
    }${result.missing_keys?.length ? `；缺少字段：${result.missing_keys.join(', ')}` : ''}${
      result.upstream_api ? `；上游接口：${result.upstream_api}` : ''
    }${typeof result.upstream_status === 'number' ? `；上游状态：${result.upstream_status}` : ''}${
      result.upstream_content_type ? `；上游类型：${result.upstream_content_type}` : ''
    }${result.upstream_ret?.length ? `；上游返回：${result.upstream_ret.join(' | ')}` : ''}`;

  const loadData = async () => {
    setLoading(true);
    try {
      const [profileData, bindingData, bindingStatus] = await Promise.all([
        client.get<UserProfile>('/auth/profile'),
        client.get<BindingState>('/accounts/binding'),
        client.get<{ gateway: GatewayStatus }>('/accounts/binding/status'),
      ]);
      setProfile(profileData);
      setBinding(bindingData);
      setGatewayStatus(bindingStatus.gateway ?? null);
      if (bindingData.account) {
        setXianyuId(bindingData.account.xianyu_id ?? '');
        setNickname(bindingData.account.nickname ?? '');
      }
    } catch (error) {
      console.error('加载账号信息失败', error);
    } finally {
      setLoading(false);
    }
  };

  const applyResolvedProfile = (result?: BindingValidationResult) => {
    const profile = result?.profile;
    if (!profile) {
      return;
    }
    if (!xianyuId.trim() && profile.resolved_xianyu_id) {
      setXianyuId(profile.resolved_xianyu_id);
    }
    if (!nickname.trim() && (profile.resolved_nickname || profile.display_name || profile.display_nick)) {
      setNickname(profile.resolved_nickname || profile.display_name || profile.display_nick || '');
    }
  };

  const handleCheck = async () => {
    if (!cookie.trim()) {
      setFeedback({
        tone: 'warning',
        title: '请先填写 Cookie',
        message: '你还没有粘贴网页登录 Cookie，先按下方教程复制后再校验。',
      });
      Alert.alert('信息不完整', '请先填写网页登录 Cookie');
      return;
    }

    setChecking(true);
    try {
      const result = await client.post<BindingValidationResult>('/accounts/binding/check', {
        xianyu_id: xianyuId.trim() || undefined,
        nickname: nickname.trim(),
        cookie: cookie.trim(),
      });
      applyResolvedProfile(result);
      setLastValidation(result);
      setFeedback({
        tone: result.ok ? 'success' : 'warning',
        title: result.ok ? 'Cookie 校验通过' : 'Cookie 校验未通过',
        message: buildValidationSummary(result),
      });

      Alert.alert(
        result.ok ? '校验通过' : '校验未通过',
        `${result.message}\n健康分：${Math.round(result.health_score * 100)}${
          result.profile?.resolved_xianyu_id ? `\n识别账号：${result.profile.resolved_xianyu_id}` : ''
        }${
          result.profile?.resolved_nickname ? `\n识别昵称：${result.profile.resolved_nickname}` : ''
        }${
          typeof result.unread_total === 'number' ? `\n最近未读：${result.unread_total}` : ''
        }${
          result.missing_keys?.length ? `\n缺少字段：${result.missing_keys.join(', ')}` : ''
        }${
          result.upstream_api ? `\n上游接口：${result.upstream_api}` : ''
        }${
          typeof result.upstream_status === 'number' ? `\n上游状态：${result.upstream_status}` : ''
        }${
          result.upstream_content_type ? `\n上游类型：${result.upstream_content_type}` : ''
        }${
          result.upstream_ret?.length ? `\n上游返回：${result.upstream_ret.join('\n')}` : ''
        }`
      );
    } catch (error: any) {
      setLastValidation(null);
      setFeedback({
        tone: 'danger',
        title: '校验失败',
        message: error?.response?.data?.detail ?? '请稍后重试',
      });
      Alert.alert('校验失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setChecking(false);
    }
  };

  const handleSave = async () => {
    if (!cookie.trim()) {
      setFeedback({
        tone: 'warning',
        title: '请先填写 Cookie',
        message: '你还没有粘贴网页登录 Cookie，先按下方教程复制后再保存绑定。',
      });
      Alert.alert('信息不完整', '请先填写网页登录 Cookie');
      return;
    }

    setSaving(true);
    try {
      const result = await client.put<BindingState & { message?: string; validation?: BindingValidationResult }>(
        '/accounts/binding',
        {
          xianyu_id: xianyuId.trim() || undefined,
          nickname: nickname.trim(),
          cookie: cookie.trim(),
        }
      );
      setBinding(result);
      applyResolvedProfile(result.validation);
      if (result.validation) {
        setLastValidation(result.validation);
      }
      setCookie('');
      await loadData();
      setFeedback({
        tone: 'success',
        title: '绑定已保存',
        message: result.message ?? '闲鱼账号绑定已保存，可以继续连接实时通道或同步最近会话。',
      });
      Alert.alert('保存成功', result.message ?? '闲鱼账号绑定已保存');
    } catch (error: any) {
      setFeedback({
        tone: 'danger',
        title: '保存失败',
        message: error?.response?.data?.detail ?? '请稍后重试',
      });
      Alert.alert('保存失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setSaving(false);
    }
  };

  const handleSync = async () => {
    setSyncing(true);
    try {
      const result = await client.post<{
        message: string;
        sessions_total: number;
        messages_total: number;
        customers_total: number;
      }>('/accounts/binding/sync', {
        fetch_sessions: 8,
        messages_per_session: 20,
        preview_only: false,
      });
      await loadData();
      setFeedback({
        tone: 'success',
        title: '会话同步完成',
        message: `${result.message}；会话 ${result.sessions_total} 条，消息 ${result.messages_total} 条，客户 ${result.customers_total} 位。`,
      });
      Alert.alert(
        '同步完成',
        `${result.message}\n会话：${result.sessions_total}\n消息：${result.messages_total}\n客户：${result.customers_total}\n现在可以回到“消息”页查看同步进来的闲鱼会话。`
      );
    } catch (error: any) {
      setFeedback({
        tone: 'danger',
        title: '同步失败',
        message: error?.response?.data?.detail ?? '请稍后重试',
      });
      Alert.alert('同步失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setSyncing(false);
    }
  };

  const handleConnectGateway = async () => {
    setConnectingGateway(true);
    try {
      const result = await client.post<{ message: string; status: GatewayStatus }>('/accounts/binding/connect', {
        auto_start_live: true,
      });
      setGatewayStatus(result.status);
      await loadData();
      setFeedback({
        tone: 'success',
        title: '实时通道已连接',
        message: result.message ?? '闲鱼实时通道已连接，可以开始真实同步。',
      });
      Alert.alert('连接成功', result.message ?? '闲鱼实时通道已连接');
    } catch (error: any) {
      setFeedback({
        tone: 'danger',
        title: '连接失败',
        message: error?.response?.data?.detail ?? '请稍后重试',
      });
      Alert.alert('连接失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setConnectingGateway(false);
    }
  };

  const handleToggleLive = async (nextActive: boolean) => {
    setTogglingLive(true);
    try {
      const result = await client.post<{ message: string; status: GatewayStatus }>(
        nextActive ? '/accounts/binding/live/start' : '/accounts/binding/live/stop'
      );
      setGatewayStatus(result.status);
      setFeedback({
        tone: nextActive ? 'success' : 'info',
        title: nextActive ? '实时同步已启动' : '实时同步已停止',
        message: result.message,
      });
      Alert.alert(nextActive ? '实时同步已启动' : '实时同步已停止', result.message);
    } catch (error: any) {
      setFeedback({
        tone: 'danger',
        title: '操作失败',
        message: error?.response?.data?.detail ?? '请稍后重试',
      });
      Alert.alert('操作失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setTogglingLive(false);
    }
  };

  const handleResetConnection = () => {
    Alert.alert('切换服务器', '这会退出当前商家账号，并回到服务器配置页。', [
      { text: '取消', style: 'cancel' },
      {
        text: '继续',
        style: 'destructive',
        onPress: () => {
          resetConnection().catch(() => {
            Alert.alert('操作失败', '请稍后重试');
          });
        },
      },
    ]);
  };

  const account = binding?.account;
  const bindingStatus = account?.status ?? 'unbound';
  const cookieSummary = account?.cookie_summary;
  const liveActive = Boolean(gatewayStatus?.live_active);
  const gatewayConnected = Boolean(gatewayStatus?.connected);
  const gatewayEnabled = gatewayStatus?.enabled !== false;

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="on-drag"
    >
      <Card style={styles.hero}>
        <Card.Content style={styles.heroContent}>
          <Avatar.Text size={72} label="卖" style={styles.avatar} color={xianyuColors.text} />
          <Text style={styles.name}>{profile?.username ?? username ?? '闲鱼卖家'}</Text>
          <Text style={styles.email}>角色：{profile?.role ?? 'operator'}</Text>
          <View style={styles.badges}>
            <Chip style={styles.statusChip}>商家后台已登录</Chip>
            <Chip style={bindingStatus === 'active' ? styles.activeChip : styles.warnChip}>
              {bindingStatus === 'active' ? '闲鱼 Cookie 可用' : '闲鱼待绑定'}
            </Chip>
          </View>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>商家自有服务器</Text>
          <Divider style={styles.divider} />
          <Text style={styles.item}>商家账号：{profile?.username ?? username ?? '未登录'}</Text>
          <Text style={styles.item}>角色：{profile?.role ?? 'operator'}</Text>
          <Text style={styles.item}>服务器：{apiBaseUrl ? deriveServerOrigin(apiBaseUrl) : '未配置'}</Text>
          <Text style={styles.helperText}>
            当前为商家自托管模式，配置、模板、消息和账号数据都保存在商家自己的服务器。
          </Text>
          <Button mode="outlined" onPress={handleResetConnection} style={styles.switchButton}>
            切换服务器
          </Button>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>闲鱼账号绑定</Text>
          <Divider style={styles.divider} />
          <TextInput
            mode="outlined"
            label="闲鱼 ID"
            value={xianyuId}
            onChangeText={setXianyuId}
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="闲鱼昵称"
            value={nickname}
            onChangeText={setNickname}
            style={styles.input}
          />
          <TextInput
            mode="outlined"
            label="网页登录 Cookie"
            value={cookie}
            onChangeText={setCookie}
            multiline
            numberOfLines={6}
            autoCapitalize="none"
            autoCorrect={false}
            style={styles.input}
          />
          <Text style={styles.helperText}>
            推荐在电脑浏览器登录闲鱼后复制完整 Cookie。当前版本会先做真实闲鱼登录态校验，再把绑定信息安全保存到商家自有服务器。
          </Text>
          <Card style={styles.guideCard}>
            <Card.Content>
              <Text style={styles.guideTitle}>如何复制 Cookie</Text>
              <View style={styles.guideTagRow}>
                <Chip compact style={styles.tipChip}>推荐用电脑操作</Chip>
                <Chip compact style={styles.tipChip}>闲鱼 ID / 昵称可先留空</Chip>
              </View>
              {cookieGuideSteps.map((item) => (
                <View key={item.step} style={styles.guideStep}>
                  <View style={styles.guideStepBadge}>
                    <Text style={styles.guideStepBadgeText}>{item.step}</Text>
                  </View>
                  <View style={styles.guideStepBody}>
                    <Text style={styles.guideStepTitle}>{item.title}</Text>
                    <Text style={styles.guideStepText}>{item.detail}</Text>
                  </View>
                </View>
              ))}
              <View style={styles.cookieExampleBox}>
                <Text style={styles.cookieExampleTitle}>Cookie 示例格式</Text>
                <Text style={styles.cookieExampleText} numberOfLines={3}>
                  cookie2=...; t=...; _tb_token_=...; _m_h5_tk=...; _m_h5_tk_enc=...; tfstk=...
                </Text>
              </View>
            </Card.Content>
          </Card>

          {feedback && (
            <View
              style={[
                styles.feedbackBox,
                feedback.tone === 'success'
                  ? styles.feedbackSuccess
                  : feedback.tone === 'warning'
                    ? styles.feedbackWarning
                    : feedback.tone === 'danger'
                      ? styles.feedbackDanger
                      : styles.feedbackInfo,
              ]}
            >
              <Text style={styles.feedbackTitle}>{feedback.title}</Text>
              <Text style={styles.feedbackText}>{feedback.message}</Text>
            </View>
          )}

          {lastValidation && (
            <View style={styles.resultPanel}>
              <Text style={styles.resultTitle}>最近一次校验结果</Text>
              <Text style={styles.resultItem}>校验状态：{lastValidation.ok ? '通过' : '失败'}</Text>
              <Text style={styles.resultItem}>系统状态：{lastValidation.status || '未知'}</Text>
              <Text style={styles.resultItem}>
                识别账号：{lastValidation.profile?.resolved_xianyu_id || lastValidation.profile?.main_user_id || lastValidation.profile?.user_id || '未识别'}
              </Text>
              <Text style={styles.resultItem}>
                识别昵称：{lastValidation.profile?.resolved_nickname || lastValidation.profile?.display_name || lastValidation.profile?.display_nick || '未识别'}
              </Text>
              <Text style={styles.resultItem}>
                最近未读：{typeof lastValidation.unread_total === 'number' ? lastValidation.unread_total : '未知'}
              </Text>
              <Text style={styles.resultItem}>
                检测字段：{lastValidation.cookie_keys?.length ? lastValidation.cookie_keys.join(', ') : '未识别'}
              </Text>
              {lastValidation.missing_keys?.length ? (
                <Text style={[styles.resultItem, styles.warnText]}>
                  缺少关键字段：{lastValidation.missing_keys.join(', ')}
                </Text>
              ) : null}
              {lastValidation.missing_recommended_keys?.length ? (
                <Text style={styles.resultItem}>
                  建议补齐：{lastValidation.missing_recommended_keys.join(', ')}
                </Text>
              ) : null}
              {lastValidation.upstream_api ? (
                <Text style={styles.resultItem}>上游接口：{lastValidation.upstream_api}</Text>
              ) : null}
              {typeof lastValidation.upstream_status === 'number' ? (
                <Text style={styles.resultItem}>上游状态：{lastValidation.upstream_status}</Text>
              ) : null}
              {lastValidation.upstream_content_type ? (
                <Text style={styles.resultItem}>上游类型：{lastValidation.upstream_content_type}</Text>
              ) : null}
              {lastValidation.upstream_ret?.length ? (
                <View style={styles.diagnosticBox}>
                  <Text style={styles.diagnosticTitle}>上游返回</Text>
                  {lastValidation.upstream_ret.map((item) => (
                    <Text key={item} style={styles.diagnosticText}>
                      • {item}
                    </Text>
                  ))}
                </View>
              ) : null}
              {lastValidation.upstream_excerpt ? (
                <View style={styles.diagnosticBox}>
                  <Text style={styles.diagnosticTitle}>上游响应片段</Text>
                  <Text style={styles.diagnosticText}>{lastValidation.upstream_excerpt}</Text>
                </View>
              ) : null}
              {lastValidation.request_context ? (
                <View style={styles.diagnosticBox}>
                  <Text style={styles.diagnosticTitle}>当前请求环境</Text>
                  <Text style={styles.diagnosticText}>
                    Referer：{lastValidation.request_context.referer || '未知'}
                  </Text>
                  <Text style={styles.diagnosticText}>
                    Origin：{lastValidation.request_context.origin || '未知'}
                  </Text>
                  <Text style={styles.diagnosticText}>
                    UA：{lastValidation.request_context.user_agent || '未知'}
                  </Text>
                </View>
              ) : null}
            </View>
          )}

          <View style={styles.actionRow}>
            <Button mode="outlined" onPress={handleCheck} loading={checking} style={styles.actionButton}>
              真实校验
            </Button>
            <Button mode="contained" onPress={handleSave} loading={saving} style={styles.actionButton}>
              保存绑定
            </Button>
          </View>
          <Button mode="contained-tonal" onPress={handleSync} loading={syncing} style={styles.syncButton}>
            同步最近会话
          </Button>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>当前绑定状态</Text>
          <Divider style={styles.divider} />
          {loading ? (
            <Text style={styles.helperText}>正在读取绑定状态...</Text>
          ) : account ? (
            <>
              <Text style={styles.item}>闲鱼 ID：{account.xianyu_id}</Text>
              <Text style={styles.item}>昵称：{account.nickname || '未填写'}</Text>
              <Text style={styles.item}>状态：{account.status}</Text>
              <Text style={styles.item}>健康分：{Math.round((account.health_score ?? 0) * 100)}</Text>
              <Text style={styles.item}>
                最近校验：{account.last_active ? new Date(account.last_active).toLocaleString() : '暂无'}
              </Text>
              <Text style={styles.item}>
                Cookie 字段：{cookieSummary?.cookie_keys?.join(', ') || '暂无'}
              </Text>
              {cookieSummary?.missing_keys?.length ? (
                <Text style={[styles.item, styles.warnText]}>
                  缺少关键字段：{cookieSummary.missing_keys.join(', ')}
                </Text>
              ) : null}
            </>
          ) : (
            <Text style={styles.helperText}>还没有绑定闲鱼账号。</Text>
          )}
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>实时通道状态</Text>
          <Divider style={styles.divider} />
          <View style={styles.badges}>
            <Chip style={gatewayConnected ? styles.activeChip : styles.warnChip}>
              {gatewayConnected ? '实时通道已连接' : gatewayEnabled ? '实时通道未连接' : '网关未启用'}
            </Chip>
            <Chip style={liveActive ? styles.activeChip : styles.statusChip}>
              {liveActive ? '实时同步进行中' : '实时同步未启动'}
            </Chip>
          </View>
          <Text style={styles.item}>运行模式：{gatewayStatus?.live_mode ?? 'idle'}</Text>
          <Text style={styles.item}>
            最近同步：{gatewayStatus?.last_sync_at ? new Date(gatewayStatus.last_sync_at).toLocaleString() : '暂无'}
          </Text>
          <Text style={styles.item}>
            最近信号：{gatewayStatus?.last_signal_at ? new Date(gatewayStatus.last_signal_at).toLocaleString() : '暂无'}
          </Text>
          {gatewayStatus?.last_error ? (
            <Text style={[styles.item, styles.warnText]}>异常：{gatewayStatus.last_error}</Text>
          ) : (
            <Text style={styles.helperText}>登录态有效时，实时通道会持续同步最近会话并支持真实发送。</Text>
          )}
          <View style={styles.actionRow}>
            <Button
              mode="outlined"
              onPress={handleConnectGateway}
              loading={connectingGateway}
              disabled={!account}
              style={styles.actionButton}
            >
              连接实时通道
            </Button>
            <Button
              mode="contained"
              onPress={() => handleToggleLive(!liveActive)}
              loading={togglingLive}
              disabled={!account || !gatewayConnected}
              style={styles.actionButton}
            >
              {liveActive ? '停止实时同步' : '启动实时同步'}
            </Button>
          </View>
        </Card.Content>
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  hero: {
    marginBottom: 16,
    borderRadius: 24,
    backgroundColor: xianyuColors.primaryWash,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    ...xianyuShadow,
  },
  heroContent: { alignItems: 'center', paddingVertical: 24 },
  avatar: { backgroundColor: '#FFE2A1', marginBottom: 12 },
  name: { fontSize: 22, fontWeight: '900', color: xianyuColors.text },
  email: { fontSize: 14, color: xianyuColors.textMuted, marginTop: 6 },
  badges: { flexDirection: 'row', gap: 8, flexWrap: 'wrap', justifyContent: 'center', marginTop: 14 },
  statusChip: { backgroundColor: '#FFF5D6' },
  activeChip: { backgroundColor: '#E6F7EE' },
  warnChip: { backgroundColor: '#FFF1E8' },
  card: {
    marginBottom: 16,
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  sectionTitle: { fontSize: 18, fontWeight: '900', color: xianyuColors.text, marginBottom: 8 },
  divider: { marginBottom: 12 },
  item: { fontSize: 14, color: xianyuColors.text, marginBottom: 10, lineHeight: 20 },
  helperText: { fontSize: 12, color: xianyuColors.textMuted, lineHeight: 18, marginTop: 4 },
  input: { backgroundColor: '#fff', marginBottom: 12 },
  guideCard: {
    marginTop: 12,
    marginBottom: 12,
    borderRadius: 20,
    backgroundColor: '#FFF9EC',
    borderWidth: 1,
    borderColor: '#F4D9A6',
  },
  guideTitle: { fontSize: 15, fontWeight: '900', color: xianyuColors.text, marginBottom: 10 },
  guideTagRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 },
  tipChip: { backgroundColor: '#FFF1DA' },
  guideStep: { flexDirection: 'row', alignItems: 'flex-start', marginBottom: 12 },
  guideStepBadge: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#FFB347',
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 10,
    marginTop: 1,
  },
  guideStepBadgeText: { color: '#fff', fontWeight: '900', fontSize: 13 },
  guideStepBody: { flex: 1 },
  guideStepTitle: { fontSize: 14, fontWeight: '800', color: xianyuColors.text, marginBottom: 4 },
  guideStepText: { fontSize: 12, lineHeight: 18, color: xianyuColors.textMuted },
  cookieExampleBox: {
    marginTop: 6,
    backgroundColor: '#fff',
    borderRadius: 12,
    padding: 12,
    borderWidth: 1,
    borderColor: '#F6E6CA',
  },
  cookieExampleTitle: { fontSize: 12, fontWeight: '800', color: xianyuColors.text, marginBottom: 4 },
  cookieExampleText: { fontSize: 12, lineHeight: 18, color: '#7A6347' },
  feedbackBox: {
    borderRadius: 14,
    padding: 12,
    marginBottom: 12,
  },
  feedbackSuccess: { backgroundColor: '#EAF7EE', borderWidth: 1, borderColor: '#BEE3CC' },
  feedbackWarning: { backgroundColor: '#FFF6E5', borderWidth: 1, borderColor: '#F3D08A' },
  feedbackDanger: { backgroundColor: '#FFF0ED', borderWidth: 1, borderColor: '#F2B2A7' },
  feedbackInfo: { backgroundColor: '#EEF5FF', borderWidth: 1, borderColor: '#C9DDFB' },
  feedbackTitle: { fontSize: 13, fontWeight: '900', color: xianyuColors.text, marginBottom: 4 },
  feedbackText: { fontSize: 12, lineHeight: 18, color: xianyuColors.textMuted },
  resultPanel: {
    backgroundColor: '#fff',
    borderRadius: 12,
    padding: 12,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#F6E6CA',
  },
  resultTitle: { fontSize: 13, fontWeight: '900', color: xianyuColors.text, marginBottom: 8 },
  resultItem: { fontSize: 12, lineHeight: 18, color: xianyuColors.textMuted, marginBottom: 4 },
  diagnosticBox: {
    marginTop: 8,
    backgroundColor: '#FFF9EC',
    borderRadius: 10,
    padding: 10,
    borderWidth: 1,
    borderColor: '#F4D9A6',
  },
  diagnosticTitle: { fontSize: 12, fontWeight: '900', color: xianyuColors.text, marginBottom: 6 },
  diagnosticText: { fontSize: 11, lineHeight: 17, color: '#7A6347', marginBottom: 4 },
  actionRow: { flexDirection: 'row', gap: 12, marginTop: 8 },
  actionButton: { flex: 1, borderRadius: 12 },
  syncButton: { marginTop: 12, borderRadius: 12 },
  switchButton: { marginTop: 10, borderRadius: 12, alignSelf: 'flex-start' },
  warnText: { color: xianyuColors.danger },
});
