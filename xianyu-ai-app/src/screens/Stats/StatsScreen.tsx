import React, { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { Card } from 'react-native-paper';
import client from '../../api/client';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface OverviewStats {
  today: { messages: number; orders: number; revenue: number; new_customers: number };
  trends: { messages: string; orders: string; revenue: string };
}

interface OperationStats {
  products: { total: number; active: number; low_stock: number };
  shipping: { pending_shipments: number };
  customers: { high_value: number };
}

export default function StatsScreen() {
  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [operations, setOperations] = useState<OperationStats | null>(null);

  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = async () => {
    try {
      const [overview, operationStats] = await Promise.all([
        client.get<OverviewStats>('/stats/overview'),
        client.get<OperationStats>('/stats/operations'),
      ]);
      setStats(overview);
      setOperations(operationStats);
    } catch (error) {
      console.error('加载统计失败', error);
    }
  };

  if (!stats || !operations) {
    return (
      <View style={styles.loadingWrap}>
        <Text style={styles.loadingText}>正在整理商家经营数据...</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <Card style={styles.heroCard}>
        <Card.Content>
          <Text style={styles.eyebrow}>经营驾驶舱</Text>
          <Text style={styles.title}>今天值得先看的 4 个指标</Text>
          <Text style={styles.subtitle}>这里的数据直接来自商家自己的服务器，不再是固定演示值。</Text>
        </Card.Content>
      </Card>

      <View style={styles.grid}>
        <Card style={styles.metricCard}>
          <Card.Content>
            <Text style={styles.metricLabel}>今日消息</Text>
            <Text style={styles.metricValue}>{stats.today.messages}</Text>
            <Text style={styles.metricTrend}>{stats.trends.messages}</Text>
          </Card.Content>
        </Card>
        <Card style={styles.metricCard}>
          <Card.Content>
            <Text style={styles.metricLabel}>今日订单</Text>
            <Text style={styles.metricValue}>{stats.today.orders}</Text>
            <Text style={styles.metricTrend}>{stats.trends.orders}</Text>
          </Card.Content>
        </Card>
        <Card style={styles.metricCard}>
          <Card.Content>
            <Text style={styles.metricLabel}>今日收入</Text>
            <Text style={styles.metricValue}>¥{stats.today.revenue}</Text>
            <Text style={styles.metricTrend}>{stats.trends.revenue}</Text>
          </Card.Content>
        </Card>
        <Card style={styles.metricCard}>
          <Card.Content>
            <Text style={styles.metricLabel}>新增客户</Text>
            <Text style={styles.metricValue}>{stats.today.new_customers}</Text>
            <Text style={styles.metricTrend}>今日新增</Text>
          </Card.Content>
        </Card>
      </View>

      <Card style={styles.panelCard}>
        <Card.Content>
          <Text style={styles.panelTitle}>经营提醒</Text>
          <Text style={styles.panelText}>低库存商品 {operations.products.low_stock} 个</Text>
          <Text style={styles.panelText}>待发货订单 {operations.shipping.pending_shipments} 笔</Text>
          <Text style={styles.panelText}>高价值客户 {operations.customers.high_value} 位</Text>
          <Text style={styles.panelText}>当前在售商品 {operations.products.active} 个</Text>
        </Card.Content>
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  loadingWrap: { flex: 1, justifyContent: 'center', alignItems: 'center', backgroundColor: xianyuColors.background },
  loadingText: { color: xianyuColors.textMuted },
  heroCard: {
    borderRadius: 24,
    backgroundColor: xianyuColors.primaryWash,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    marginBottom: 16,
    ...xianyuShadow,
  },
  eyebrow: { fontSize: 12, fontWeight: '900', color: xianyuColors.primaryDeep, marginBottom: 6 },
  title: { fontSize: 24, fontWeight: '900', color: xianyuColors.text },
  subtitle: { marginTop: 8, lineHeight: 20, color: xianyuColors.textMuted },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 12, marginBottom: 16 },
  metricCard: {
    width: '47%',
    borderRadius: 20,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  metricLabel: { fontSize: 12, color: xianyuColors.textMuted },
  metricValue: { fontSize: 24, fontWeight: '900', color: xianyuColors.primaryDeep, marginVertical: 8 },
  metricTrend: { fontSize: 12, color: '#1F8B4C' },
  panelCard: {
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  panelTitle: { fontSize: 16, fontWeight: '900', color: xianyuColors.text, marginBottom: 12 },
  panelText: { fontSize: 14, color: xianyuColors.textMuted, marginBottom: 8, lineHeight: 20 },
});
