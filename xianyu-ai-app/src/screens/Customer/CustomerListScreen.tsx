import React, { useState, useEffect } from 'react';
import { View, FlatList, Text, StyleSheet, RefreshControl, TouchableOpacity } from 'react-native';
import { Avatar, Card, Badge, Chip } from 'react-native-paper';
import { useNavigation } from '@react-navigation/native';
import client from '../../api/client';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface Customer {
  id: string;
  name: string;
  level: string;
  message_count: number;
  total_spent: number;
  tags: string[];
}

export default function CustomerListScreen() {
  const navigation = useNavigation();
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    loadCustomers();
  }, []);

  const loadCustomers = async () => {
    setLoading(true);
    try {
      const data = await client.get('/customers');
      setCustomers(data.customers);
    } catch (error) {
      console.error('加载客户失败', error);
    } finally {
      setLoading(false);
    }
  };

  const handlePress = (customer: Customer) => {
    (navigation as any).navigate('CustomerDetail', { id: customer.id, customer });
  };

  const getLevelColor = (level: string) => {
    const colors: Record<string, string> = { VIP: '#FFD700', '老客户': '#4CAF50', '新客户': '#2196F3' };
    return colors[level] || '#999';
  };

  const renderItem = ({ item }: { item: Customer }) => (
    <TouchableOpacity onPress={() => handlePress(item)}>
      <Card style={styles.card}>
        <Card.Content>
          <View style={styles.row}>
            <Avatar.Text size={48} label={item.name[0]} />
            <View style={styles.info}>
              <View style={styles.header}>
                <Text style={styles.name}>{item.name}</Text>
                <Badge style={{ backgroundColor: getLevelColor(item.level) }}>{item.level}</Badge>
              </View>
              <Text style={styles.stats}>💬 {item.message_count} 条消息 | 💰 ¥{item.total_spent}</Text>
              <View style={styles.tags}>
                {item.tags.slice(0, 3).map((tag, index) => (
                  <Chip key={index} mode="outlined" style={styles.chip} textStyle={{ fontSize: 11 }}>
                    {tag}
                  </Chip>
                ))}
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
        data={customers}
        renderItem={renderItem}
        keyExtractor={(item) => item.id}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={loadCustomers} />}
        contentContainerStyle={styles.list}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  list: { padding: 16 },
  card: {
    marginBottom: 12,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    backgroundColor: '#fff',
    ...xianyuShadow,
  },
  row: { flexDirection: 'row', alignItems: 'center' },
  info: { flex: 1, marginLeft: 12 },
  header: { flexDirection: 'row', alignItems: 'center', marginBottom: 4 },
  name: { fontSize: 16, fontWeight: '800', marginRight: 8, color: xianyuColors.text },
  stats: { fontSize: 12, color: xianyuColors.textMuted, marginBottom: 4 },
  tags: { flexDirection: 'row', flexWrap: 'wrap', gap: 4 },
  chip: { height: 24 },
  arrow: { fontSize: 24, color: '#D2B88E' },
});
