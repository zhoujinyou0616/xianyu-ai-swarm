import React from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { Avatar, Card, Chip, Divider } from 'react-native-paper';

export default function AccountScreen() {
  return (
    <ScrollView style={styles.container}>
      <Card style={styles.userCard}>
        <Card.Content style={styles.userContent}>
          <Avatar.Text size={72} label="卖" />
          <Text style={styles.name}>闲鱼卖家</Text>
          <Text style={styles.email}>seller@example.com</Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>账号信息</Text>
          <Divider style={styles.divider} />
          <Text style={styles.item}>手机号：138****8888</Text>
          <Text style={styles.item}>邮箱：seller@example.com</Text>
          <Text style={styles.item}>注册时间：2026-01-01</Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>账号绑定</Text>
          <Divider style={styles.divider} />
          <View style={styles.row}>
            <Text style={styles.item}>闲鱼账号</Text>
            <Chip>已绑定</Chip>
          </View>
          <View style={styles.row}>
            <Text style={styles.item}>微信账号</Text>
            <Chip>已绑定</Chip>
          </View>
        </Card.Content>
      </Card>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f5f5f5' },
  userCard: { margin: 16, borderRadius: 12 },
  userContent: { alignItems: 'center', padding: 24 },
  name: { fontSize: 22, fontWeight: 'bold', marginTop: 12 },
  email: { fontSize: 14, color: '#666', marginTop: 4 },
  card: { margin: 16, marginTop: 0, borderRadius: 12 },
  sectionTitle: { fontSize: 18, fontWeight: 'bold', marginBottom: 8 },
  divider: { marginBottom: 12 },
  item: { fontSize: 15, color: '#333', marginBottom: 10 },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 },
});
