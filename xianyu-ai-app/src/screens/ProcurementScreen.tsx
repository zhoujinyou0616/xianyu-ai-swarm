import React, { useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text } from 'react-native';
import { Card } from 'react-native-paper';
import client from '../api/client';
import { xianyuColors, xianyuShadow } from '../theme/xianyuTheme';

interface InventoryStatus {
  total_products: number;
  low_stock: number;
  out_of_stock: number;
  overstocked: number;
}

interface PurchaseList {
  total_items: number;
  items: Array<{
    product_id: string;
    product_name: string;
    recommended_quantity: number;
    urgency: string;
  }>;
}

export const ProcurementScreen: React.FC = () => {
  const [status, setStatus] = useState<InventoryStatus | null>(null);
  const [purchaseList, setPurchaseList] = useState<PurchaseList | null>(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      const [inventoryStatus, items] = await Promise.all([
        client.get<InventoryStatus>('/procurement/inventory-status'),
        client.get<PurchaseList>('/procurement/purchase-list'),
      ]);
      setStatus(inventoryStatus);
      setPurchaseList(items);
    } catch (error) {
      console.error('加载采购数据失败', error);
    }
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.title}>采购管理</Text>
          <Text style={styles.bodyText}>商品总数：{status?.total_products ?? '--'}</Text>
          <Text style={styles.bodyText}>低库存：{status?.low_stock ?? '--'}</Text>
          <Text style={styles.bodyText}>缺货：{status?.out_of_stock ?? '--'}</Text>
          <Text style={styles.bodyText}>高库存：{status?.overstocked ?? '--'}</Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>建议补货清单</Text>
          {purchaseList?.items.length ? (
            purchaseList.items.map((item) => (
              <Text key={item.product_id} style={styles.bodyText}>
                • {item.product_name}：建议补 {item.recommended_quantity} 件（{item.urgency}）
              </Text>
            ))
          ) : (
            <Text style={styles.bodyText}>当前没有需要优先补货的商品。</Text>
          )}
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
