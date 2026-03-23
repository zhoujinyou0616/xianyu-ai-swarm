import React from 'react';
import { ScrollView, StyleSheet, Text } from 'react-native';
import { Card, Chip } from 'react-native-paper';

export default function AboutScreen() {
  return (
    <ScrollView style={styles.container}>
      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.title}>闲鱼 AI 客服系统</Text>
          <Text style={styles.subtitle}>移动端原型 + 智能客服后端</Text>
          <Chip style={styles.chip}>Version 1.0.0</Chip>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>产品说明</Text>
          <Text style={styles.body}>
            当前版本聚焦消息处理、商品管理、客户画像、AI 配置以及运营工具入口，用于验证 AI 闲鱼智能客服的核心业务流程。
          </Text>
        </Card.Content>
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f5f5f5' },
  card: { margin: 16, borderRadius: 12 },
  title: { fontSize: 24, fontWeight: 'bold', color: '#222' },
  subtitle: { fontSize: 15, color: '#666', marginTop: 8, marginBottom: 12 },
  chip: { alignSelf: 'flex-start' },
  sectionTitle: { fontSize: 18, fontWeight: 'bold', marginBottom: 8 },
  body: { fontSize: 14, lineHeight: 22, color: '#666' },
});
