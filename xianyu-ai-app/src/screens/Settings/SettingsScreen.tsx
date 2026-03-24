import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Avatar, Card, List } from 'react-native-paper';
import { useNavigation } from '@react-navigation/native';
import client from '../../api/client';
import { useSession } from '../../context/SessionContext';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface OverviewStats {
  today: {
    messages: number;
    orders: number;
    revenue: number;
  };
}

export default function SettingsScreen() {
  const navigation = useNavigation();
  const { signOut } = useSession();
  const [stats, setStats] = useState<OverviewStats | null>(null);

  useEffect(() => {
    loadStats();
  }, []);

  const loadStats = async () => {
    try {
      const data = await client.get<OverviewStats>('/stats/overview');
      setStats(data);
    } catch (error) {
      console.error('加载统计失败', error);
    }
  };

  const menuSections = [
    {
      title: '商家助手',
      items: [
        ['商家指挥台', '一句话分析经营重点、生成话术', 'message-processing-outline', 'Copilot'],
        ['AI 配置', '自动回复、行业预设、转人工规则', 'robot', 'AIConfig'],
        ['通知配置', '消息提醒、免打扰时段', 'bell-outline', 'NotificationConfig'],
        ['消息模板', '欢迎语、议价回复、发货催付', 'message-text-outline', 'MessageTemplates'],
        ['议价策略', '客户分层折扣与到底价规则', 'cash-multiple', 'NegotiationStrategy'],
      ],
    },
    {
      title: '经营工具',
      items: [
        ['数据统计', '消息、订单、收入一览', 'chart-line', 'Stats'],
        ['营销中心', '文案、促销、商品优化', 'bullhorn-outline', 'Marketing'],
        ['采购管理', '库存、补货、采购建议', 'package-variant-closed', 'Procurement'],
        ['发货管理', '快递选择、标签、物流跟踪', 'truck-delivery-outline', 'Shipping'],
      ],
    },
    {
      title: '账号服务',
      items: [
        ['账号管理', '查看绑定状态和店铺信息', 'account-circle-outline', 'Account'],
        ['浏览器执行器', '手机控制，电脑浏览器真实执行', 'monitor-dashboard', 'BrowserAgent'],
        ['帮助与反馈', '使用说明、常见问题', 'help-circle-outline', 'Help'],
        ['关于我们', '版本信息与产品介绍', 'information-outline', 'About'],
      ],
    },
  ] as const;

  const handleLogout = () => {
    Alert.alert('退出登录', '退出后将返回商家登录页', [
      { text: '取消', style: 'cancel' },
      {
        text: '退出',
        style: 'destructive',
        onPress: () => {
          signOut().catch(() => {
            Alert.alert('退出失败', '请稍后重试');
          });
        },
      },
    ]);
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <View style={styles.hero}>
        <View style={styles.heroGlow} />
        <Avatar.Text size={70} label="鱼" style={styles.avatar} color={xianyuColors.text} />
        <Text style={styles.shopName}>闲鱼商家中心</Text>
        <Text style={styles.shopMeta}>更像一个会做生意的店铺助手，而不是后台工具。</Text>

        <View style={styles.statsWrap}>
          <View style={styles.statCard}>
            <Text style={styles.statValue}>{stats?.today.messages ?? '--'}</Text>
            <Text style={styles.statLabel}>今日消息</Text>
          </View>
          <View style={styles.statCard}>
            <Text style={styles.statValue}>{stats?.today.orders ?? '--'}</Text>
            <Text style={styles.statLabel}>订单</Text>
          </View>
          <View style={styles.statCard}>
            <Text style={styles.statValue}>{stats ? `¥${stats.today.revenue}` : '--'}</Text>
            <Text style={styles.statLabel}>收入</Text>
          </View>
        </View>
      </View>

      {menuSections.map((section) => (
        <Card key={section.title} style={styles.sectionCard}>
          <Card.Content>
            <Text style={styles.sectionTitle}>{section.title}</Text>
            {section.items.map(([title, description, icon, target], index) => (
              <List.Item
                key={title}
                title={title}
                description={description}
                titleStyle={styles.itemTitle}
                descriptionStyle={styles.itemDescription}
                style={[
                  styles.listItem,
                  index !== section.items.length - 1 ? styles.listItemDivider : undefined,
                ]}
                left={(props) => (
                  <List.Icon
                    {...props}
                    icon={icon}
                    color={xianyuColors.primaryDeep}
                    style={styles.listIcon}
                  />
                )}
                right={(props) => <List.Icon {...props} icon="chevron-right" color="#C0A57D" />}
                onPress={() => (navigation as any).navigate(target)}
              />
            ))}
          </Card.Content>
        </Card>
      ))}

      <TouchableOpacity style={styles.logout} onPress={handleLogout}>
        <Text style={styles.logoutText}>退出登录</Text>
      </TouchableOpacity>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  hero: {
    backgroundColor: xianyuColors.primaryWash,
    borderRadius: 28,
    padding: 22,
    marginBottom: 18,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    overflow: 'hidden',
    ...xianyuShadow,
  },
  heroGlow: {
    position: 'absolute',
    right: -10,
    top: -16,
    width: 120,
    height: 120,
    borderRadius: 60,
    backgroundColor: 'rgba(255, 196, 60, 0.22)',
  },
  avatar: { backgroundColor: '#FFE2A1', alignSelf: 'center', marginBottom: 12 },
  shopName: { fontSize: 24, fontWeight: '900', color: xianyuColors.text, textAlign: 'center' },
  shopMeta: {
    fontSize: 13,
    color: xianyuColors.textMuted,
    lineHeight: 20,
    marginTop: 8,
    textAlign: 'center',
  },
  statsWrap: { flexDirection: 'row', gap: 10, marginTop: 20 },
  statCard: {
    flex: 1,
    backgroundColor: 'rgba(255,255,255,0.86)',
    borderRadius: 18,
    paddingVertical: 14,
    alignItems: 'center',
  },
  statValue: { fontSize: 20, fontWeight: '900', color: xianyuColors.primaryDeep },
  statLabel: { fontSize: 12, color: xianyuColors.textMuted, marginTop: 4 },
  sectionCard: {
    marginBottom: 14,
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  sectionTitle: {
    fontSize: 15,
    fontWeight: '900',
    color: xianyuColors.text,
    marginBottom: 6,
  },
  listItem: { paddingHorizontal: 0, paddingVertical: 4 },
  listItemDivider: {
    borderBottomWidth: 1,
    borderBottomColor: '#F6EBD8',
  },
  itemTitle: { color: xianyuColors.text, fontWeight: '700' },
  itemDescription: { color: xianyuColors.textMuted },
  listIcon: {
    width: 40,
    height: 40,
    borderRadius: 20,
    backgroundColor: xianyuColors.primaryWash,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: 6,
  },
  logout: {
    marginTop: 8,
    backgroundColor: '#FFF1E8',
    borderRadius: 18,
    paddingVertical: 16,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: '#FFD9C7',
  },
  logoutText: { color: xianyuColors.danger, fontSize: 16, fontWeight: '800' },
});
