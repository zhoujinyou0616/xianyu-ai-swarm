import React, { useState, useEffect } from 'react';
import { View, FlatList, TouchableOpacity, Text, StyleSheet, RefreshControl } from 'react-native';
import { Card, Chip } from 'react-native-paper';
import { useIsFocused, useNavigation } from '@react-navigation/native';
import client from '../../api/client';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface Product {
  id: string;
  name: string;
  price: number;
  stock: number;
  status: string;
  image?: string;
  category?: string;
}

export default function ProductListScreen() {
  const [products, setProducts] = useState<Product[]>([]);
  const [loading, setLoading] = useState(false);
  const navigation = useNavigation();
  const isFocused = useIsFocused();

  useEffect(() => {
    loadProducts();
  }, []);

  useEffect(() => {
    if (!isFocused) {
      return;
    }
    const timer = setInterval(() => {
      loadProducts();
    }, 12000);
    return () => clearInterval(timer);
  }, [isFocused]);

  const loadProducts = async () => {
    setLoading(true);
    try {
      const data = await client.get('/products');
      setProducts(data.products);
    } catch (error) {
      console.error('加载商品失败', error);
    } finally {
      setLoading(false);
    }
  };

  const handlePress = (product: Product) => {
    (navigation as any).navigate('ProductDetail', { id: product.id });
  };

  const renderItem = ({ item }: { item: Product }) => (
    <TouchableOpacity onPress={() => handlePress(item)}>
      <Card style={styles.card}>
        <Card.Content>
          <View style={styles.row}>
            <View style={styles.imagePlaceholder}>
              <Text style={styles.imageText}>📷</Text>
            </View>
            <View style={styles.info}>
              <Text style={styles.name}>{item.name}</Text>
              <Text style={styles.price}>¥{item.price}</Text>
              <View style={styles.tags}>
                <Chip mode="outlined" style={styles.chip}>库存: {item.stock}</Chip>
                <Chip 
                  mode="outlined" 
                  style={[styles.chip, { backgroundColor: item.status === '在售' ? '#E8F5E9' : '#FFEBEE' }]}
                >
                  {item.status}
                </Chip>
              </View>
            </View>
            <Text style={styles.arrow}>›</Text>
          </View>
        </Card.Content>
      </Card>
    </TouchableOpacity>
  );

  return (
    <View style={styles.container}>
      <FlatList
        data={products}
        renderItem={renderItem}
        keyExtractor={(item) => item.id}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={loadProducts} />}
        contentContainerStyle={styles.list}
        ListHeaderComponent={
          <View style={styles.hero}>
            <Text style={styles.heroTitle}>真实商品信息</Text>
            <Text style={styles.heroText}>
              商品列表来自当前店铺同步到本地的数据。绑定浏览器执行器后，会随着真实会话和商品详情一起更新。
            </Text>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  list: { padding: 16 },
  hero: {
    padding: 18,
    marginBottom: 14,
    borderRadius: 22,
    backgroundColor: xianyuColors.primaryWash,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    ...xianyuShadow,
  },
  heroTitle: { fontSize: 22, fontWeight: '900', color: xianyuColors.text, marginBottom: 8 },
  heroText: { color: xianyuColors.textMuted, lineHeight: 20 },
  card: {
    marginBottom: 12,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    backgroundColor: '#fff',
    ...xianyuShadow,
  },
  row: { flexDirection: 'row', alignItems: 'center' },
  imagePlaceholder: {
    width: 60,
    height: 60,
    borderRadius: 18,
    backgroundColor: xianyuColors.primaryWash,
    justifyContent: 'center',
    alignItems: 'center',
  },
  imageText: { fontSize: 24 },
  info: { flex: 1, marginLeft: 12 },
  name: { fontSize: 16, fontWeight: '800', marginBottom: 4, color: xianyuColors.text },
  price: { fontSize: 20, color: xianyuColors.primaryDeep, fontWeight: '900', marginBottom: 8 },
  tags: { flexDirection: 'row', gap: 8 },
  chip: { height: 28 },
  arrow: { fontSize: 24, color: '#D2B88E' },
});
