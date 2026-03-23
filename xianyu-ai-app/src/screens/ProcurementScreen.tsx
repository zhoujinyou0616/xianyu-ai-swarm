import React from 'react';
import { View, Text, StyleSheet, ScrollView } from 'react-native';

export const ProcurementScreen: React.FC = () => {
  return (
    <ScrollView style={styles.container}>
      <Text style={styles.title}>📦 采购管理</Text>
      
      <View style={styles.card}>
        <Text style={styles.label}>库存状态</Text>
        <Text style={styles.value}>正常</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.label}>低库存商品</Text>
        <Text style={styles.value}>3件</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.label}>缺货商品</Text>
        <Text style={styles.value}>1件</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.label}>采购建议</Text>
        <Text style={styles.suggestion}>建议补货4件商品</Text>
      </View>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: '#f5f5f5' },
  title: { fontSize: 24, fontWeight: 'bold', marginBottom: 20 },
  card: { backgroundColor: 'white', padding: 16, borderRadius: 8, marginBottom: 12 },
  label: { fontSize: 16, color: '#666', marginBottom: 8 },
  value: { fontSize: 20, fontWeight: 'bold' },
  suggestion: { fontSize: 16, color: '#007AFF' },
});
