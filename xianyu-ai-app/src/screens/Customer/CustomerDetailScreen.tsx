import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, ScrollView } from 'react-native';
import { Avatar, Card, Badge, Chip, Divider, Button } from 'react-native-paper';
import { useRoute } from '@react-navigation/native';
import client from '../../api/client';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface CustomerProfile {
  id: string;
  name: string;
  level: string;
  message_count: number;
  total_spent: number;
  tags: string[];
  last_contact: string;
  preferences?: string[];
  purchase_history?: any[];
}

export default function CustomerDetailScreen() {
  const route = useRoute();
  const initialCustomer = (route.params as any)?.customer as CustomerProfile | undefined;
  const [profile, setProfile] = useState<CustomerProfile | null>(initialCustomer ?? null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const customerId = (route.params as any)?.id;
    if (customerId) {
      loadProfile(customerId);
    }
  }, [route.params]);

  const loadProfile = async (customerId: string) => {
    setLoading(true);
    try {
      const [basicResult, profileResult] = await Promise.allSettled([
        client.get(`/customers/${customerId}`),
        client.get(`/customers/${customerId}/profile`),
      ]);

      const basic = basicResult.status === 'fulfilled' ? basicResult.value : {};
      const nestedProfile =
        profileResult.status === 'fulfilled' ? profileResult.value?.profile ?? {} : {};

      const preferenceList = Array.isArray(nestedProfile.preferences)
        ? nestedProfile.preferences
        : Object.entries(nestedProfile.preferences ?? {}).map(
            ([key, value]) => `${key}: ${String(value)}`
          );

      setProfile({
        id: basic.id ?? initialCustomer?.id ?? customerId,
        name: basic.name ?? initialCustomer?.name ?? '匿名用户',
        level: basic.level ?? initialCustomer?.level ?? '新客户',
        message_count: initialCustomer?.message_count ?? 0,
        total_spent: initialCustomer?.total_spent ?? 0,
        tags: initialCustomer?.tags ?? Object.keys(nestedProfile.behavior ?? {}),
        last_contact: initialCustomer?.last_contact ?? '暂无记录',
        preferences: preferenceList,
        purchase_history: nestedProfile.purchase_history ?? [],
      });
    } catch (error) {
      console.error('加载客户画像失败', error);
    } finally {
      setLoading(false);
    }
  };

  const getLevelColor = (level: string) => {
    const colors: Record<string, string> = {
      VIP: '#FFD700',
      '老客户': '#4CAF50',
      '新客户': '#2196F3',
    };
    return colors[level] || '#999';
  };

  if (loading && !profile) {
    return (
      <View style={styles.container}>
        <Text>加载中...</Text>
      </View>
    );
  }

  if (!profile) {
    return (
      <View style={styles.container}>
        <Text>未找到客户信息</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container}>
      <Card style={styles.headerCard}>
        <Card.Content style={styles.header}>
          <Avatar.Text size={80} label={profile.name[0]} />
          <Text style={styles.name}>{profile.name}</Text>
          <Badge style={[styles.badge, { backgroundColor: getLevelColor(profile.level) }]}>
            {profile.level}
          </Badge>
        </Card.Content>
      </Card>

      <Card style={styles.statsCard}>
        <Card.Content>
          <View style={styles.statsRow}>
            <View style={styles.statItem}>
              <Text style={styles.statValue}>{profile.message_count}</Text>
              <Text style={styles.statLabel}>消息数</Text>
            </View>
            <View style={styles.divider} />
            <View style={styles.statItem}>
              <Text style={styles.statValue}>¥{profile.total_spent}</Text>
              <Text style={styles.statLabel}>消费总额</Text>
            </View>
          </View>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>客户标签</Text>
          <Divider style={styles.divider} />
          <View style={styles.tagsContainer}>
            {profile.tags.map((tag, index) => (
              <Chip key={index} mode="outlined" style={styles.tag}>
                {tag}
              </Chip>
            ))}
          </View>
        </Card.Content>
      </Card>

      {profile.preferences && profile.preferences.length > 0 && (
        <Card style={styles.card}>
          <Card.Content>
            <Text style={styles.sectionTitle}>客户偏好</Text>
            <Divider style={styles.divider} />
            {profile.preferences.map((pref, index) => (
              <View key={index} style={styles.preferenceItem}>
                <Text style={styles.bullet}>•</Text>
                <Text style={styles.preferenceText}>{pref}</Text>
              </View>
            ))}
          </Card.Content>
        </Card>
      )}

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>联系信息</Text>
          <Divider style={styles.divider} />
          <Text style={styles.infoText}>最后联系：{profile.last_contact}</Text>
        </Card.Content>
      </Card>

      <View style={styles.actions}>
        <Button mode="contained" style={styles.button} icon="message">
          发送消息
        </Button>
        <Button mode="outlined" style={styles.button} icon="tag">
          编辑标签
        </Button>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  headerCard: {
    margin: 16,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  header: { alignItems: 'center', padding: 24 },
  name: { fontSize: 24, fontWeight: '900', marginTop: 16, marginBottom: 8, color: xianyuColors.text },
  badge: { marginTop: 4 },
  statsCard: {
    margin: 16,
    marginTop: 0,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  statsRow: { flexDirection: 'row', justifyContent: 'space-around' },
  statItem: { alignItems: 'center', flex: 1 },
  statValue: { fontSize: 24, fontWeight: '900', color: xianyuColors.primaryDeep },
  statLabel: { fontSize: 14, color: xianyuColors.textMuted, marginTop: 4 },
  divider: { width: 1, height: 40, backgroundColor: '#e0e0e0' },
  card: {
    margin: 16,
    marginTop: 0,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  sectionTitle: { fontSize: 18, fontWeight: '900', marginBottom: 8, color: xianyuColors.text },
  tagsContainer: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  tag: { marginRight: 8, marginBottom: 8 },
  preferenceItem: { flexDirection: 'row', marginBottom: 8 },
  bullet: { fontSize: 16, marginRight: 8, color: xianyuColors.primaryDeep },
  preferenceText: { flex: 1, fontSize: 14, color: xianyuColors.textMuted },
  infoText: { fontSize: 14, color: xianyuColors.textMuted },
  actions: { padding: 16, gap: 12 },
  button: { borderRadius: 12 },
});
