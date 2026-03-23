import React, { useState } from 'react';
import { View, Text, TouchableOpacity, StyleSheet, ScrollView } from 'react-native';

export const MarketingScreen: React.FC = () => {
  const [selectedStyle, setSelectedStyle] = useState('promotional');

  return (
    <ScrollView style={styles.container}>
      <Text style={styles.title}>📢 营销中心</Text>
      
      <View style={styles.section}>
        <Text style={styles.subtitle}>朋友圈文案生成</Text>
        <TouchableOpacity style={styles.button}>
          <Text style={styles.buttonText}>生成文案</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.section}>
        <Text style={styles.subtitle}>商品优化</Text>
        <TouchableOpacity style={styles.button}>
          <Text style={styles.buttonText}>一键优化</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.section}>
        <Text style={styles.subtitle}>促销活动</Text>
        <TouchableOpacity style={styles.button}>
          <Text style={styles.buttonText}>创建促销</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
};

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: '#f5f5f5' },
  title: { fontSize: 24, fontWeight: 'bold', marginBottom: 20 },
  subtitle: { fontSize: 18, fontWeight: '600', marginBottom: 10 },
  section: { backgroundColor: 'white', padding: 16, borderRadius: 8, marginBottom: 16 },
  button: { backgroundColor: '#007AFF', padding: 12, borderRadius: 8, alignItems: 'center' },
  buttonText: { color: 'white', fontSize: 16, fontWeight: '600' },
});
