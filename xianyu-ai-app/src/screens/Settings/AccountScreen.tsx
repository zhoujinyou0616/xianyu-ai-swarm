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

export default function AccountScreen() {
  const { apiBaseUrl, username, resetConnection } = useSession();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [binding, setBinding] = useState<BindingState | null>(null);
  const [xianyuId, setXianyuId] = useState('');
  const [nickname, setNickname] = useState('');
  const [cookie, setCookie] = useState('');
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [profileData, bindingData] = await Promise.all([
        client.get<UserProfile>('/auth/profile'),
        client.get<BindingState>('/accounts/binding'),
      ]);
      setProfile(profileData);
      setBinding(bindingData);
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

  const handleCheck = async () => {
    if (!xianyuId.trim() || !cookie.trim()) {
      Alert.alert('信息不完整', '请先填写闲鱼 ID 和 Cookie');
      return;
    }

    setChecking(true);
    try {
      const result = await client.post<{
        ok: boolean;
        message: string;
        missing_keys: string[];
        health_score: number;
      }>('/accounts/binding/check', {
        xianyu_id: xianyuId.trim(),
        nickname: nickname.trim(),
        cookie: cookie.trim(),
      });

      Alert.alert(
        result.ok ? '校验通过' : '校验未通过',
        `${result.message}\n健康分：${Math.round(result.health_score * 100)}${
          result.missing_keys?.length ? `\n缺少字段：${result.missing_keys.join(', ')}` : ''
        }`
      );
    } catch (error: any) {
      Alert.alert('校验失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setChecking(false);
    }
  };

  const handleSave = async () => {
    if (!xianyuId.trim() || !cookie.trim()) {
      Alert.alert('信息不完整', '请先填写闲鱼 ID 和 Cookie');
      return;
    }

    setSaving(true);
    try {
      const result = await client.put<BindingState & { message?: string }>('/accounts/binding', {
        xianyu_id: xianyuId.trim(),
        nickname: nickname.trim(),
        cookie: cookie.trim(),
      });
      setBinding(result);
      setCookie('');
      Alert.alert('保存成功', result.message ?? '闲鱼账号绑定已保存');
    } catch (error: any) {
      Alert.alert('保存失败', error?.response?.data?.detail ?? '请稍后重试');
    } finally {
      setSaving(false);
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

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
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
            推荐在电脑浏览器登录闲鱼后复制完整 Cookie。当前版本会做关键字段校验并安全保存到商家自有服务器，为后续真实消息同步做准备。
          </Text>

          <View style={styles.actionRow}>
            <Button mode="outlined" onPress={handleCheck} loading={checking} style={styles.actionButton}>
              校验 Cookie
            </Button>
            <Button mode="contained" onPress={handleSave} loading={saving} style={styles.actionButton}>
              保存绑定
            </Button>
          </View>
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
  actionRow: { flexDirection: 'row', gap: 12, marginTop: 8 },
  actionButton: { flex: 1, borderRadius: 12 },
  switchButton: { marginTop: 10, borderRadius: 12, alignSelf: 'flex-start' },
  warnText: { color: xianyuColors.danger },
});
