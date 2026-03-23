import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, ScrollView, Image } from 'react-native';
import { Card, Chip, Button, Divider } from 'react-native-paper';
import { useRoute } from '@react-navigation/native';
import client from '../../api/client';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface ProductDetail {
  id: string;
  name: string;
  price: number;
  stock: number;
  status: string;
  category: string;
  description?: string;
  knowledge?: string[];
}

export default function ProductDetailScreen() {
  const route = useRoute();
  const [product, setProduct] = useState<ProductDetail | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const productId = (route.params as any)?.id;
    if (productId) {
      loadProduct(productId);
    }
  }, [route.params]);

  const loadProduct = async (productId: string) => {
    setLoading(true);
    try {
      const [productResult, knowledgeResult] = await Promise.allSettled([
        client.get(`/products/${productId}`),
        client.get(`/products/${productId}/knowledge`),
      ]);
      const data = productResult.status === 'fulfilled' ? productResult.value : null;
      const knowledge =
        knowledgeResult.status === 'fulfilled'
          ? (knowledgeResult.value?.knowledge ?? []).map(
              (item: { question: string; answer: string }) => `${item.question}: ${item.answer}`
            )
          : [];

      if (data) {
        setProduct({ ...data, knowledge });
      }
    } catch (error) {
      console.error('加载商品详情失败', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading || !product) {
    return (
      <View style={styles.container}>
        <Text>加载中...</Text>
      </View>
    );
  }

  return (
    <ScrollView style={styles.container}>
      <Card style={styles.imageCard}>
        <View style={styles.imagePlaceholder}>
          <Text style={styles.imageText}>📷</Text>
          <Text style={styles.imageLabel}>商品图片</Text>
        </View>
      </Card>

      <Card style={styles.infoCard}>
        <Card.Content>
          <Text style={styles.name}>{product.name}</Text>
          <View style={styles.priceRow}>
            <Text style={styles.priceLabel}>价格：</Text>
            <Text style={styles.price}>¥{product.price}</Text>
          </View>
          <View style={styles.tags}>
            <Chip mode="outlined" style={styles.chip}>
              {product.category}
            </Chip>
            <Chip
              mode="outlined"
              style={[
                styles.chip,
                { backgroundColor: product.status === '在售' ? '#E8F5E9' : '#FFEBEE' },
              ]}
            >
              {product.status}
            </Chip>
            <Chip mode="outlined" style={styles.chip}>
              库存: {product.stock}
            </Chip>
          </View>
        </Card.Content>
      </Card>

      {product.description && (
        <Card style={styles.card}>
          <Card.Content>
            <Text style={styles.sectionTitle}>商品描述</Text>
            <Divider style={styles.divider} />
            <Text style={styles.description}>{product.description}</Text>
          </Card.Content>
        </Card>
      )}

      {product.knowledge && product.knowledge.length > 0 && (
        <Card style={styles.card}>
          <Card.Content>
            <Text style={styles.sectionTitle}>商品知识库</Text>
            <Divider style={styles.divider} />
            {product.knowledge.map((item, index) => (
              <View key={index} style={styles.knowledgeItem}>
                <Text style={styles.bullet}>•</Text>
                <Text style={styles.knowledgeText}>{item}</Text>
              </View>
            ))}
          </Card.Content>
        </Card>
      )}

      <View style={styles.actions}>
        <Button mode="contained" style={styles.button}>
          编辑商品
        </Button>
        <Button mode="outlined" style={styles.button}>
          更新知识库
        </Button>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  imageCard: {
    margin: 16,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  imagePlaceholder: {
    height: 200,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: xianyuColors.primaryWash,
  },
  imageText: { fontSize: 48 },
  imageLabel: { fontSize: 14, color: xianyuColors.textMuted, marginTop: 8 },
  infoCard: {
    margin: 16,
    marginTop: 0,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  name: { fontSize: 24, fontWeight: '900', marginBottom: 12, color: xianyuColors.text },
  priceRow: { flexDirection: 'row', alignItems: 'center', marginBottom: 12 },
  priceLabel: { fontSize: 16, color: xianyuColors.textMuted },
  price: { fontSize: 28, fontWeight: '900', color: xianyuColors.primaryDeep },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { marginRight: 8 },
  card: {
    margin: 16,
    marginTop: 0,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  sectionTitle: { fontSize: 18, fontWeight: '900', marginBottom: 8, color: xianyuColors.text },
  divider: { marginBottom: 12 },
  description: { fontSize: 15, lineHeight: 24, color: xianyuColors.text },
  knowledgeItem: { flexDirection: 'row', marginBottom: 8 },
  bullet: { fontSize: 16, marginRight: 8, color: xianyuColors.primaryDeep },
  knowledgeText: { flex: 1, fontSize: 14, color: xianyuColors.textMuted },
  actions: { padding: 16, gap: 12 },
  button: { borderRadius: 12 },
});
