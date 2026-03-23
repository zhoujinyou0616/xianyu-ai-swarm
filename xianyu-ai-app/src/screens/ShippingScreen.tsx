import React from 'react';
import { View, Text, StyleSheet, ScrollView } from 'react-native';

export const ShippingScreen: React.FC = () => {
  return (
    <ScrollView style={styles.container}>
      <Text style={styles.title}>🚚 发货管理</Text>
      
      <View style={styles.card}>
        <Text style={styles.subtitle}>智能快递选择</Text>
        <Text style={styles.info}>推荐：顺丰速运</Text>
        <Text style={styles.detail}>预计1天到达</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.subtitle}>发货标签</Text>
        <Text style={styles.info}>快速生成发货标签</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.subtitle}>物流跟踪</Text>
        <Text style={styles.info}>实时查询物流状态</Text>
      </View>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: '#f5f5f5' },
  title: { fontSize: 24, fontWeight: 'bold', marginBottom: 20 },
  card: { backgroundColor: 'white', padding: 16, borderRadius: 8, marginBottom: 12 },
  subtitle: { fontSize: 18, fontWeight: '600', marginBottom: 8 },
  info: { fontSize: 16, color: '#333', marginBottom: 4 },
  detail: { fontSize: 14, color: '#666' },
});
