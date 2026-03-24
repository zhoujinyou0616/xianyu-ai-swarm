import React, { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { Button, Card } from 'react-native-paper';
import client from '../api/client';
import { xianyuColors, xianyuShadow } from '../theme/xianyuTheme';

interface MarketingSummary {
  total_products: number;
  active_products: number;
  knowledge_count: number;
  best_time: string;
  top_product?: { id: string; title: string; price: number } | null;
}

export const MarketingScreen: React.FC = () => {
  const [summary, setSummary] = useState<MarketingSummary | null>(null);
  const [momentCopy, setMomentCopy] = useState('');

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const data = await client.get<MarketingSummary>('/marketing/summary');
      setSummary(data);
      if (data.top_product?.id) {
        const copy = await client.post<{ content: string }>(
          `/marketing/create-moment?product_id=${data.top_product.id}&style=promotional`
        );
        setMomentCopy(copy.content);
      }
    } catch (error) {
      console.error('加载营销数据失败', error);
    }
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <Card style={styles.heroCard}>
        <Card.Content>
          <Text style={styles.eyebrow}>营销中心</Text>
          <Text style={styles.title}>用商家自己的商品生成内容</Text>
          <Text style={styles.subtitle}>不再是固定文案，而是基于当前商品库和知识库给建议。</Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>经营概况</Text>
          <Text style={styles.bodyText}>商品总数：{summary?.total_products ?? '--'}</Text>
          <Text style={styles.bodyText}>在售商品：{summary?.active_products ?? '--'}</Text>
          <Text style={styles.bodyText}>商品知识条目：{summary?.knowledge_count ?? '--'}</Text>
          <Text style={styles.bodyText}>建议发圈时间：{summary?.best_time ?? '--'}</Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>推荐文案</Text>
          <Text style={styles.bodyText}>{momentCopy || '正在生成推荐文案...'}</Text>
          <Button mode="contained" style={styles.primaryButton} onPress={loadData}>
            重新生成
          </Button>
        </Card.Content>
      </Card>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  heroCard: {
    borderRadius: 24,
    backgroundColor: xianyuColors.primaryWash,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    marginBottom: 16,
    ...xianyuShadow,
  },
  card: {
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    marginBottom: 16,
    ...xianyuShadow,
  },
  eyebrow: { fontSize: 12, fontWeight: '900', color: xianyuColors.primaryDeep, marginBottom: 6 },
  title: { fontSize: 24, fontWeight: '900', color: xianyuColors.text },
  subtitle: { color: xianyuColors.textMuted, lineHeight: 20, marginTop: 8 },
  sectionTitle: { fontSize: 16, fontWeight: '900', color: xianyuColors.text, marginBottom: 12 },
  bodyText: { fontSize: 14, color: xianyuColors.textMuted, lineHeight: 22, marginBottom: 8 },
  primaryButton: { marginTop: 12, borderRadius: 14, backgroundColor: xianyuColors.primaryDeep },
});
