import React, { useMemo, useState } from 'react';
import { Alert, Platform, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Button, Card, SegmentedButtons, TextInput } from 'react-native-paper';
import axios from 'axios';
import {
  DEFAULT_API_BASE_URL,
  deriveHealthUrl,
  normalizeApiBaseUrl,
} from '../../lib/selfHostStorage';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface Props {
  initialApiBaseUrl?: string | null;
  onAuthenticated: (payload: {
    apiBaseUrl: string;
    token: string;
    username: string;
  }) => Promise<void>;
}

type Mode = 'login' | 'register';
type FeedbackTone = 'success' | 'warning' | 'danger' | 'info';

export default function SelfHostedLoginScreen({ initialApiBaseUrl, onAuthenticated }: Props) {
  const [mode, setMode] = useState<Mode>('login');
  const [serverUrl, setServerUrl] = useState(initialApiBaseUrl ?? DEFAULT_API_BASE_URL);
  const [username, setUsername] = useState('admin');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(false);
  const [feedback, setFeedback] = useState<null | { tone: FeedbackTone; title: string; message: string }>(null);

  const normalizedApiBaseUrl = useMemo(() => normalizeApiBaseUrl(serverUrl), [serverUrl]);

  const handleHealthCheck = async () => {
    if (!serverUrl.trim()) {
      Alert.alert('缺少服务器地址', '请先填写商家服务器地址，推荐使用 https://域名:13000');
      return;
    }
    setChecking(true);
    try {
      const { data } = await axios.get(deriveHealthUrl(normalizedApiBaseUrl), {
        timeout: 6000,
      });
      setFeedback({
        tone: 'success',
        title: '服务器连接成功',
        message: `服务状态：${data.status ?? 'ok'}。可以继续登录商家后台。`,
      });
      Alert.alert('连接成功', `服务器状态：${data.status ?? 'ok'}`);
    } catch (error) {
      setFeedback({
        tone: 'danger',
        title: '服务器连接失败',
        message: '请检查服务器地址、端口和网络连通性。',
      });
      Alert.alert('连接失败', '请检查服务器地址、端口和网络连通性');
    } finally {
      setChecking(false);
    }
  };

  const handleSubmit = async () => {
    if (!serverUrl.trim()) {
      Alert.alert('缺少服务器地址', '请先填写商家服务器地址');
      return;
    }
    if (!username.trim() || !password.trim()) {
      Alert.alert('信息不完整', '请填写账号和密码');
      return;
    }

    setLoading(true);
    try {
      setFeedback({
        tone: 'info',
        title: mode === 'register' ? '正在初始化管理员' : '正在登录',
        message: '已发起请求，请稍候。',
      });
      if (mode === 'register') {
        await axios.post(
          `${normalizedApiBaseUrl}/auth/register`,
          {
            username: username.trim(),
            password,
          },
          {
            timeout: 10000,
          }
        );
      }

      const { data } = await axios.post(
        `${normalizedApiBaseUrl}/auth/login`,
        {
          username: username.trim(),
          password,
        },
        {
          timeout: 10000,
        }
      );

      const authPayload = {
        apiBaseUrl: normalizedApiBaseUrl,
        token: data.access_token,
        username: username.trim(),
      };

      setFeedback({
        tone: 'success',
        title: '登录成功',
        message: '正在进入商家后台…',
      });

      if (Platform.OS === 'web' && typeof window !== 'undefined') {
        await onAuthenticated(authPayload);
        return;
      }

      await onAuthenticated(authPayload);
    } catch (error: any) {
      const detail =
        error?.response?.data?.detail ??
        (mode === 'register' ? '管理员初始化或登录失败' : '登录失败');
      setFeedback({
        tone: 'danger',
        title: mode === 'register' ? '初始化失败' : '登录失败',
        message: String(detail),
      });
      Alert.alert(mode === 'register' ? '初始化失败' : '登录失败', String(detail));
    } finally {
      setLoading(false);
    }
  };

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
      keyboardDismissMode="on-drag"
    >
      <Card style={styles.hero}>
        <Card.Content>
          <Text style={styles.title}>闲鱼 AI 客服</Text>
          <Text style={styles.subtitle}>商家自托管接入</Text>
          <Text style={styles.description}>
            首次使用先填写商家自己的服务器地址；所有消息、模板、配置和账号数据都保存在商家自己的服务器。
          </Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>1. 服务器连接</Text>
          <TextInput
            mode="outlined"
            label="服务器地址"
            placeholder="https://域名:13000"
            value={serverUrl}
            onChangeText={setServerUrl}
            autoCapitalize="none"
            autoCorrect={false}
            style={styles.input}
            testID="server-url-input"
          />
          <Text style={styles.helperText}>支持填写 `https://域名:13000`，也兼容完整 `.../api/v1` 地址。</Text>
          <Button mode="outlined" onPress={handleHealthCheck} loading={checking}>
            测试服务器连通性
          </Button>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>2. 商家账号</Text>
          <SegmentedButtons
            value={mode}
            onValueChange={(value) => setMode(value as Mode)}
            buttons={[
              { value: 'login', label: '登录' },
              { value: 'register', label: '初始化管理员' },
            ]}
            style={styles.segment}
          />
          <TextInput
            mode="outlined"
            label="用户名"
            placeholder="请输入用户名"
            value={username}
            onChangeText={setUsername}
            autoCapitalize="none"
            autoCorrect={false}
            style={styles.input}
            testID="username-input"
          />
          <TextInput
            mode="outlined"
            label="密码"
            placeholder="请输入密码"
            value={password}
            onChangeText={setPassword}
            secureTextEntry
            style={styles.input}
            testID="password-input"
          />
          <Text style={styles.helperText}>
            {mode === 'register'
              ? '仅首次安装或管理员创建新账号时使用。'
              : '登录成功后，App 会自动连接到商家自有服务器。'}
          </Text>
          <Button
            mode="contained"
            onPress={handleSubmit}
            loading={loading}
            style={styles.primaryButton}
            testID="login-submit-button"
          >
            {mode === 'register' ? '初始化并登录' : '登录商家后台'}
          </Button>
          {feedback ? (
            <View
              style={[
                styles.feedbackBox,
                feedback.tone === 'success'
                  ? styles.feedbackSuccess
                  : feedback.tone === 'danger'
                    ? styles.feedbackDanger
                    : feedback.tone === 'warning'
                      ? styles.feedbackWarning
                      : styles.feedbackInfo,
              ]}
            >
              <Text style={styles.feedbackTitle}>{feedback.title}</Text>
              <Text style={styles.feedbackMessage}>{feedback.message}</Text>
            </View>
          ) : null}
        </Card.Content>
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  hero: {
    borderRadius: 28,
    backgroundColor: xianyuColors.primaryWash,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    ...xianyuShadow,
  },
  card: {
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  title: { fontSize: 28, fontWeight: '900', color: xianyuColors.text },
  subtitle: { fontSize: 16, fontWeight: '700', color: xianyuColors.primaryDeep, marginTop: 6 },
  description: { fontSize: 13, lineHeight: 20, color: xianyuColors.textMuted, marginTop: 10 },
  sectionTitle: { fontSize: 18, fontWeight: '900', color: xianyuColors.text, marginBottom: 12 },
  input: { backgroundColor: '#fff', marginBottom: 12 },
  helperText: { fontSize: 12, color: xianyuColors.textMuted, lineHeight: 18, marginBottom: 12 },
  primaryButton: { marginTop: 8, borderRadius: 14, backgroundColor: xianyuColors.primaryDeep },
  segment: { marginBottom: 16 },
  feedbackBox: {
    marginTop: 12,
    borderRadius: 16,
    padding: 12,
    borderWidth: 1,
  },
  feedbackSuccess: {
    backgroundColor: '#F2FBF4',
    borderColor: '#B7E3C1',
  },
  feedbackDanger: {
    backgroundColor: '#FFF1F0',
    borderColor: '#FFCCC7',
  },
  feedbackWarning: {
    backgroundColor: '#FFF8E6',
    borderColor: '#FFD591',
  },
  feedbackInfo: {
    backgroundColor: '#F5F9FF',
    borderColor: '#B7D3FF',
  },
  feedbackTitle: {
    fontSize: 14,
    fontWeight: '800',
    color: xianyuColors.text,
  },
  feedbackMessage: {
    marginTop: 4,
    fontSize: 12,
    lineHeight: 18,
    color: xianyuColors.textMuted,
  },
});
