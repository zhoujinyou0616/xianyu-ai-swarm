import React, { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text } from 'react-native';
import { Card } from 'react-native-paper';
import client from '../api/client';
import { xianyuColors, xianyuShadow } from '../theme/xianyuTheme';

interface ShippingSummary {
  pending_shipments: number;
  recommended_courier: string;
  high_value_products: number;
}

export const ShippingScreen: React.FC = () => {
  const [summary, setSummary] = useState<ShippingSummary | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const data = await client.get<ShippingSummary>('/shipping/summary');
      setSummary(data);
    } catch (error) {
      console.error('加载发货数据失败', error);
    }
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.title}>发货管理</Text>
          <Text style={styles.bodyText}>待发货订单：{summary?.pending_shipments ?? '--'}</Text>
          <Text style={styles.bodyText}>推荐快递：{summary?.recommended_courier ?? '--'}</Text>
          <Text style={styles.bodyText}>高价值商品：{summary?.high_value_products ?? '--'}</Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>当前发货建议</Text>
          <Text style={styles.bodyText}>
            高价商品优先走顺丰保价，普通商品优先控制成本。真实物流接入后，这里会显示待发货清单和轨迹。
          </Text>
        </Card.Content>
      </Card>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  card: {
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    marginBottom: 16,
    ...xianyuShadow,
  },
  title: { fontSize: 24, fontWeight: '900', color: xianyuColors.text, marginBottom: 12 },
  sectionTitle: { fontSize: 16, fontWeight: '900', color: xianyuColors.text, marginBottom: 12 },
  bodyText: { fontSize: 14, color: xianyuColors.textMuted, lineHeight: 22, marginBottom: 8 },
});
