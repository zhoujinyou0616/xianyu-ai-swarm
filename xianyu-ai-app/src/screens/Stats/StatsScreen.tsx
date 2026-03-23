import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, ScrollView } from 'react-native';
import { Card } from 'react-native-paper';
import client from '../../api/client';

interface Stats {
  today: { messages: number; orders: number; revenue: number };
  trends: { messages: string; orders: string; revenue: string };
}

export default function StatsScreen() {
  const [stats, setStats] = useState<Stats | null>(null);

  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = async () => {
    try {
      const data = await client.get('/stats/overview');
      setStats(data);
    } catch (error) {
      console.error('加载统计失败', error);
    }
  };

  if (!stats) return <View style={styles.container}><Text>加载中...</Text></View>;

  return (
    <ScrollView style={styles.container}>
      <View style={styles.row}>
        <Card style={styles.statCard}>
          <Card.Content>
            <Text style={styles.label}>今日消息</Text>
            <Text style={styles.value}>{stats.today.messages}</Text>
            <Text style={styles.trend}>{stats.trends.messages}</Text>
          </Card.Content>
        </Card>
        <Card style={styles.statCard}>
          <Card.Content>
            <Text style={styles.label}>今日订单</Text>
            <Text style={styles.value}>{stats.today.orders}</Text>
            <Text style={styles.trend}>{stats.trends.orders}</Text>
          </Card.Content>
        </Card>
        <Card style={styles.statCard}>
          <Card.Content>
            <Text style={styles.label}>今日收入</Text>
            <Text style={styles.value}>¥{stats.today.revenue}</Text>
            <Text style={styles.trend}>{stats.trends.revenue}</Text>
          </Card.Content>
        </Card>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f5f5f5' },
  row: { flexDirection: 'row', padding: 8 },
  statCard: { flex: 1, margin: 4, alignItems: 'center' },
  label: { fontSize: 12, color: '#666', textAlign: 'center' },
  value: { fontSize: 20, fontWeight: 'bold', textAlign: 'center', marginVertical: 8 },
  trend: { fontSize: 12, color: '#4CAF50', textAlign: 'center' },
});
