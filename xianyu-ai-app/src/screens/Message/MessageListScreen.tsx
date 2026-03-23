import React, { useEffect, useMemo } from 'react';
import {
  FlatList,
  RefreshControl,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { useDispatch, useSelector } from 'react-redux';
import { useNavigation } from '@react-navigation/native';
import { Avatar, Badge } from 'react-native-paper';
import { fetchConversations, setCurrentConversation } from '../../store/messageSlice';
import { RootState } from '../../store';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

export default function MessageListScreen() {
  const dispatch = useDispatch();
  const navigation = useNavigation();
  const { conversations, loading } = useSelector((state: RootState) => state.messages);

  useEffect(() => {
    dispatch(fetchConversations() as any);
  }, [dispatch]);

  const summary = useMemo(() => {
    const unread = conversations.reduce((sum, item) => sum + item.unread_count, 0);
    const vip = conversations.filter((item) => item.customer_level === 'VIP').length;
    return { unread, vip };
  }, [conversations]);

  const handleRefresh = () => {
    dispatch(fetchConversations() as any);
  };

  const handlePress = (conversation: any) => {
    dispatch(setCurrentConversation(conversation));
    (navigation as any).navigate('MessageDetail', { id: conversation.id });
  };

  const getLevelTone = (level: string) => {
    const tones: Record<string, string> = {
      VIP: '#FFF0B3',
      老客户: '#EAF7EE',
      新客户: '#EEF5FF',
    };
    return tones[level] || '#F6EFE2';
  };

  const renderItem = ({ item }: { item: any }) => (
    <TouchableOpacity style={styles.card} onPress={() => handlePress(item)} activeOpacity={0.88}>
      <View style={styles.avatarWrap}>
        <Avatar.Text
          size={54}
          label={item.customer_name[0]}
          style={styles.avatar}
          color={xianyuColors.text}
        />
        {item.unread_count > 0 && <Badge style={styles.unreadBadge}>{item.unread_count}</Badge>}
      </View>
      <View style={styles.cardContent}>
        <View style={styles.cardHeader}>
          <Text style={styles.name}>{item.customer_name}</Text>
          <Text style={styles.time}>{new Date(item.last_time).toLocaleString()}</Text>
        </View>
        <View style={styles.metaRow}>
          <View style={[styles.levelPill, { backgroundColor: getLevelTone(item.customer_level) }]}>
            <Text style={styles.levelText}>{item.customer_level}</Text>
          </View>
          <Text style={styles.unreadText}>
            {item.unread_count > 0 ? `${item.unread_count} 条待处理` : '已跟进'}
          </Text>
        </View>
        <Text style={styles.preview} numberOfLines={2}>
          {item.last_message}
        </Text>
      </View>
    </TouchableOpacity>
  );

  return (
    <View style={styles.container}>
      <FlatList
        data={conversations}
        renderItem={renderItem}
        keyExtractor={(item) => item.id}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={handleRefresh} />}
        contentContainerStyle={styles.listContent}
        ListHeaderComponent={
          <View style={styles.hero}>
            <View style={styles.heroTop}>
              <Text style={styles.heroEyebrow}>闲鱼智能客服</Text>
              <Text style={styles.heroTitle}>今天优先处理 {summary.unread} 条消息</Text>
              <Text style={styles.heroSubtitle}>
                VIP 客户 {summary.vip} 位，建议优先处理高意向咨询。
              </Text>
            </View>
            <View style={styles.heroStats}>
              <View style={styles.heroStat}>
                <Text style={styles.heroStatValue}>{conversations.length}</Text>
                <Text style={styles.heroStatLabel}>总会话</Text>
              </View>
              <View style={styles.heroDivider} />
              <View style={styles.heroStat}>
                <Text style={styles.heroStatValue}>{summary.unread}</Text>
                <Text style={styles.heroStatLabel}>未读消息</Text>
              </View>
              <View style={styles.heroDivider} />
              <View style={styles.heroStat}>
                <Text style={styles.heroStatValue}>{summary.vip}</Text>
                <Text style={styles.heroStatLabel}>VIP</Text>
              </View>
            </View>
          </View>
        }
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  listContent: { padding: 16, paddingBottom: 28 },
  hero: {
    backgroundColor: xianyuColors.primaryWash,
    borderRadius: 24,
    padding: 18,
    marginBottom: 16,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    ...xianyuShadow,
  },
  heroTop: { marginBottom: 16 },
  heroEyebrow: { fontSize: 12, fontWeight: '800', color: xianyuColors.primaryDeep, marginBottom: 6 },
  heroTitle: { fontSize: 22, fontWeight: '900', color: xianyuColors.text, marginBottom: 6 },
  heroSubtitle: { fontSize: 13, lineHeight: 20, color: xianyuColors.textMuted },
  heroStats: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: 'rgba(255,255,255,0.78)',
    borderRadius: 18,
    paddingVertical: 14,
    paddingHorizontal: 10,
  },
  heroStat: { flex: 1, alignItems: 'center' },
  heroStatValue: { fontSize: 22, fontWeight: '900', color: xianyuColors.primaryDeep },
  heroStatLabel: { fontSize: 12, color: xianyuColors.textMuted, marginTop: 4 },
  heroDivider: { width: 1, height: 26, backgroundColor: '#EFCF93' },
  card: {
    flexDirection: 'row',
    backgroundColor: xianyuColors.card,
    borderRadius: 22,
    padding: 14,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  avatarWrap: { position: 'relative' },
  avatar: { backgroundColor: '#FFE8B5' },
  unreadBadge: {
    position: 'absolute',
    top: -6,
    right: -8,
    backgroundColor: xianyuColors.danger,
  },
  cardContent: { flex: 1, marginLeft: 12 },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start' },
  name: { fontSize: 17, fontWeight: '800', color: xianyuColors.text, flex: 1, marginRight: 12 },
  time: { fontSize: 11, color: xianyuColors.textMuted, marginTop: 2 },
  metaRow: { flexDirection: 'row', alignItems: 'center', marginTop: 8, marginBottom: 8 },
  levelPill: { paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999 },
  levelText: { fontSize: 11, fontWeight: '800', color: xianyuColors.text },
  unreadText: { marginLeft: 8, fontSize: 12, color: xianyuColors.primaryDeep, fontWeight: '700' },
  preview: { fontSize: 14, lineHeight: 20, color: '#5B4D3A' },
});
