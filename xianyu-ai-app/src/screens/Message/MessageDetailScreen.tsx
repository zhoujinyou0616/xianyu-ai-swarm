import React, { useEffect, useRef, useState } from 'react';
import {
  Alert,
  KeyboardAvoidingView,
  Platform,
  StyleSheet,
  Text,
  TextInput,
  TouchableOpacity,
  View,
  FlatList,
} from 'react-native';
import { useIsFocused, useRoute } from '@react-navigation/native';
import { Button, Card, Chip, Divider } from 'react-native-paper';
import client from '../../api/client';
import { AssistantSuggestion, ConversationControl, LiveStatus, messageApi, Message } from '../../api/message';
import { subscribeConversationNotification } from '../../lib/liveEvents';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface MessageTemplate {
  id: string;
  name: string;
  category: string;
  content: string;
}

interface AIConfig {
  auto_reply?: boolean;
}

function describeConversationControl(control?: ConversationControl | null) {
  if (!control) {
    return null;
  }
  if (control.status === 'waiting_human') {
    const remaining = Math.max(control.wait_remaining_seconds ?? 0, 0);
    const minutes = Math.floor(remaining / 60);
    const seconds = remaining % 60;
    return {
      title: '人工处理窗口中',
      body: `当前会话已为人工预留 ${control.window_minutes} 分钟处理时间，AI 将在 ${minutes}分${seconds}秒 后恢复。`,
    };
  }
  if (control.status === 'manual_control') {
    return {
      title: '人工已接管',
      body: '商家已经在当前对话发出人工回复，本轮 AI 不再介入，直到客户再次发来新消息。',
    };
  }
  if (control.status === 'ai_reenabled') {
    return {
      title: 'AI 已恢复',
      body: '人工在窗口期内没有介入，AI 已重新获得当前会话的自动回复权限。',
    };
  }
  if (control.status === 'ai_replied') {
    return {
      title: 'AI 已跟进',
      body: '这轮客户消息已经由 AI 自动处理完成。',
    };
  }
  return null;
}

export default function MessageDetailScreen() {
  const route = useRoute();
  const isFocused = useIsFocused();
  const listRef = useRef<FlatList<Message>>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputText, setInputText] = useState('');
  const [assistantSuggestion, setAssistantSuggestion] = useState<AssistantSuggestion | null>(null);
  const [liveStatus, setLiveStatus] = useState<LiveStatus | null>(null);
  const [templates, setTemplates] = useState<MessageTemplate[]>([]);
  const [latestCustomerMessageId, setLatestCustomerMessageId] = useState('');
  const [autoReplyEnabled, setAutoReplyEnabled] = useState(false);
  const [isAutoReplying, setIsAutoReplying] = useState(false);
  const conversationId = String((route.params as any)?.id ?? '');

  useEffect(() => {
    if (conversationId) {
      bootstrapConversation();
    }
  }, [conversationId]);

  useEffect(() => {
    if (!conversationId || !isFocused) {
      return;
    }

    const timer = setInterval(() => {
      loadMessages(conversationId, false, true).catch((error) => {
        console.error('实时刷新消息失败', error);
      });
      refreshLiveStatus().catch((error) => {
        console.error('刷新实时状态失败', error);
      });
    }, 8000);

    return () => clearInterval(timer);
  }, [conversationId, isFocused]);

  useEffect(() => {
    const unsubscribe = subscribeConversationNotification((event) => {
      if (event.chat_id !== conversationId) {
        return;
      }
      loadMessages(conversationId, false, true).catch((error) => {
        console.error('处理实时会话提醒失败', error);
      });
      refreshLiveStatus().catch((error) => {
        console.error('刷新实时状态失败', error);
      });
    });
    return unsubscribe;
  }, [conversationId]);

  const refreshLiveStatus = async () => {
    try {
      const status = await messageApi.getLiveStatus();
      setLiveStatus(status);
      return status;
    } catch (error) {
      console.error('加载实时状态失败', error);
      return null;
    }
  };

  const bootstrapConversation = async () => {
    try {
      const [configResult, templateResult, liveStatusResult] = await Promise.allSettled([
        client.get<AIConfig>('/config/ai'),
        client.get<{ templates?: MessageTemplate[] }>('/templates?enabled=true'),
        messageApi.getLiveStatus(),
      ]);

      const nextAutoReplyEnabled =
        configResult.status === 'fulfilled' ? Boolean(configResult.value.auto_reply) : false;
      setAutoReplyEnabled(nextAutoReplyEnabled);

      if (templateResult.status === 'fulfilled' && Array.isArray(templateResult.value.templates)) {
        setTemplates(templateResult.value.templates);
      } else {
        setTemplates([]);
      }

      if (liveStatusResult.status === 'fulfilled') {
        setLiveStatus(liveStatusResult.value);
      } else {
        setLiveStatus(null);
      }

      await loadMessages(conversationId, nextAutoReplyEnabled);
    } catch (error) {
      console.error('加载会话上下文失败', error);
    }
  };

  const hasReplyAfterLatestCustomer = (items: Message[], latestCustomerMessage: Message) =>
    items.some(
      (item) =>
        item.sender_type !== 'customer' &&
        new Date(item.create_time).getTime() > new Date(latestCustomerMessage.create_time).getTime()
    );

  const loadMessages = async (
    nextConversationId: string,
    triggerAutoReply = false,
    skipAutoRefresh = false
  ) => {
    try {
      const data = await messageApi.getMessages(nextConversationId);
      const orderedMessages = [...data.messages].reverse();
      setMessages(orderedMessages);
      const latestCustomerMessage = [...orderedMessages]
        .reverse()
        .find((message) => message.sender_type === 'customer');

      if (latestCustomerMessage) {
        setLatestCustomerMessageId(latestCustomerMessage.id);
        const aiData = await messageApi.getAIAssistant(latestCustomerMessage.id);
        setAssistantSuggestion(aiData);

        if (
          triggerAutoReply &&
          !skipAutoRefresh &&
          !hasReplyAfterLatestCustomer(orderedMessages, latestCustomerMessage)
        ) {
          await handleAutoReply(latestCustomerMessage.id, false, true);
        }
      } else {
        setLatestCustomerMessageId('');
        setAssistantSuggestion(null);
      }
    } catch (error) {
      console.error('加载消息失败', error);
    }
  };

  const handleSend = async () => {
    if (!inputText.trim() || !conversationId) return;
    try {
      await messageApi.sendMessage(conversationId, inputText);
      setInputText('');
      await loadMessages(conversationId, false, true);
    } catch (error) {
      console.error('发送失败', error);
      Alert.alert('发送失败', '消息发送失败，请稍后重试');
    }
  };

  const handleAutoReply = async (
    messageId = latestCustomerMessageId,
    force = false,
    silent = false
  ) => {
    if (!messageId || !conversationId) {
      return;
    }

    setIsAutoReplying(true);
    try {
      const result = await messageApi.autoReply(messageId, force);
      if (result.status === 'disabled') {
        if (!silent) {
          Alert.alert('自动回复未开启', '请先到“我的 > AI 配置”中开启自动回复。');
        }
        return;
      }
      if (result.status === 'manual_review') {
        if (!silent) {
          Alert.alert(
            '需要商家处理',
            result.manual_review_label
              ? `这条消息命中了“${result.manual_review_label}”规则，建议你手动确认后再回复。`
              : '这条消息命中了转人工规则，建议你手动确认后再回复。'
          );
        }
        return;
      }
      if (result.status === 'waiting_human') {
        await loadMessages(conversationId, false, true);
        if (!silent) {
          Alert.alert('已切回人工优先', result.message);
        }
        return;
      }
      if (result.status === 'manual_control') {
        await loadMessages(conversationId, false, true);
        if (!silent) {
          Alert.alert('当前由人工接管', result.message);
        }
        return;
      }

      await loadMessages(conversationId, false, true);

      if (!silent && result.reply?.content) {
        Alert.alert('AI 回复已发送', result.reply.content);
      }
    } catch (error) {
      console.error('执行自动回复失败', error);
      if (!silent) {
        Alert.alert('执行失败', 'AI 自动回复执行失败，请稍后重试');
      }
    } finally {
      setIsAutoReplying(false);
    }
  };

  const renderTemplateText = (content: string) =>
    content
      .replace(/\{discount\}/g, '300')
      .replace(/\{final_price\}/g, '5699')
      .replace(/\{price\}/g, '5999')
      .replace(/\{payment_method\}/g, '微信/支付宝');

  const handleUseTemplate = (template: MessageTemplate) => {
    setInputText(renderTemplateText(template.content));
  };

  const renderMessage = ({ item }: { item: Message }) => (
    <View
      style={[
        styles.message,
        item.sender_type === 'customer' ? styles.customerMessage : styles.aiMessage,
      ]}
    >
      {item.sender_type === 'customer' && <Text style={styles.messageSender}>👤 客户</Text>}
      {item.sender_type !== 'customer' && <Text style={styles.messageSenderAi}>🤖 回复</Text>}
      <Text
        style={[
          styles.messageText,
          item.sender_type === 'customer' ? styles.customerMessageText : styles.aiMessageText,
        ]}
      >
        {item.content}
      </Text>
      <Text style={styles.time}>
        {new Date(item.create_time).toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
        })}
      </Text>
    </View>
  );

  const renderFooter = () => (
    <View style={styles.footerPanels}>
      {liveStatus && (
        <Card style={styles.liveCard}>
          <Card.Content>
            <View style={styles.aiHeader}>
              <Text style={styles.liveTitle}>📡 实时同步</Text>
              <Chip compact style={liveStatus.live_active ? styles.statusChip : styles.manualReviewChip}>
                {liveStatus.live_active ? '已开启' : liveStatus.enabled ? '未开启' : '未配置'}
              </Chip>
            </View>
            <Divider style={styles.cardDivider} />
            <Text style={styles.metaText}>
              通道状态：{liveStatus.connected ? '已连接' : '未连接'} / {liveStatus.live_mode}
            </Text>
            <Text style={styles.metaText}>
              最近同步：{liveStatus.last_sync_at ? new Date(liveStatus.last_sync_at).toLocaleString() : '暂无'}
            </Text>
            {liveStatus.last_error ? (
              <Text style={styles.manualReviewText}>{liveStatus.last_error}</Text>
            ) : (
              <Text style={styles.metaText}>实时同步开启后，这个会话会自动刷新新消息。</Text>
            )}
          </Card.Content>
        </Card>
      )}
      {assistantSuggestion && (
        <Card style={styles.aiCard}>
          <Card.Content>
            {(() => {
              const controlDescription = describeConversationControl(
                assistantSuggestion.conversation_control
              );
              return controlDescription ? (
                <View style={styles.manualReviewBox}>
                  <Text style={styles.manualReviewTitle}>{controlDescription.title}</Text>
                  <Text style={styles.manualReviewText}>{controlDescription.body}</Text>
                </View>
              ) : null;
            })()}
            <View style={styles.aiHeader}>
              <Text style={styles.aiTitle}>🤖 AI 建议</Text>
              <Chip
                compact
                style={
                  assistantSuggestion.source === 'manual_review'
                    ? styles.manualReviewChip
                    : styles.statusChip
                }
              >
                {assistantSuggestion.source === 'manual_review'
                  ? '需人工处理'
                  : `自动回复 ${autoReplyEnabled ? '已开启' : '未开启'}`}
              </Chip>
            </View>
            <Divider style={styles.cardDivider} />
            <Text style={styles.metaText}>客户类型: {assistantSuggestion.customer_type}</Text>
            <Text style={styles.metaText}>议价空间: {assistantSuggestion.negotiation_space}</Text>
            {assistantSuggestion.manual_review_label && (
              <View style={styles.manualReviewBox}>
                <Text style={styles.manualReviewTitle}>转人工原因</Text>
                <Text style={styles.manualReviewText}>{assistantSuggestion.manual_review_label}</Text>
                <Text style={styles.manualReviewHint}>
                  这类问题建议商家亲自确认后再回复，避免自动回复带来误判。
                </Text>
              </View>
            )}
            {assistantSuggestion.customer?.clv_score !== undefined && (
              <Text style={styles.metaText}>客户价值: ¥{assistantSuggestion.customer.clv_score}</Text>
            )}
            {assistantSuggestion.customer?.tags && assistantSuggestion.customer.tags.length > 0 && (
              <View style={styles.tagRow}>
                {assistantSuggestion.customer.tags.slice(0, 4).map((tag) => (
                  <Chip key={tag} compact style={styles.templateChip}>
                    {tag}
                  </Chip>
                ))}
              </View>
            )}
            <Text style={styles.recommendLabel}>推荐回复</Text>
            <Text style={styles.aiText}>{assistantSuggestion.suggested_reply}</Text>
            {assistantSuggestion.workflow_trace && assistantSuggestion.workflow_trace.length > 0 && (
              <View style={styles.workflowBox}>
                <Text style={styles.workflowTitle}>多 Agent 处理轨迹</Text>
                {assistantSuggestion.workflow_trace.map((item) => (
                  <View key={`${item.step}-${item.timestamp}`} style={styles.workflowRow}>
                    <Chip compact style={styles.workflowChip}>
                      {item.step}
                    </Chip>
                    <Text style={styles.workflowText}>{item.summary}</Text>
                  </View>
                ))}
              </View>
            )}
            <View style={styles.aiActions}>
              <Button
                mode="contained"
                onPress={() => setInputText(assistantSuggestion.suggested_reply)}
                style={styles.aiButton}
              >
                {assistantSuggestion.source === 'manual_review' ? '填入人工回复' : '采纳建议'}
              </Button>
              {assistantSuggestion.source !== 'manual_review' &&
                assistantSuggestion.conversation_control?.status !== 'manual_control' && (
                <Button
                  mode="outlined"
                  onPress={() =>
                    handleAutoReply(
                      latestCustomerMessageId,
                      assistantSuggestion.conversation_control?.status === 'waiting_human'
                    )
                  }
                  loading={isAutoReplying}
                >
                  {assistantSuggestion.conversation_control?.status === 'waiting_human'
                    ? '立即让 AI 接管'
                    : '执行自动回复'}
                </Button>
              )}
            </View>
          </Card.Content>
        </Card>
      )}

      {templates.length > 0 && (
        <Card style={styles.templateCard}>
          <Card.Content>
            <Text style={styles.templateTitle}>📎 快捷模板</Text>
            <Divider style={styles.cardDivider} />
            <View style={styles.templateRow}>
              {templates.slice(0, 6).map((template) => (
                <Chip
                  key={template.id}
                  style={styles.templateChip}
                  onPress={() => handleUseTemplate(template)}
                >
                  {template.name}
                </Chip>
              ))}
            </View>
          </Card.Content>
        </Card>
      )}
    </View>
  );

  return (
    <KeyboardAvoidingView
      style={styles.container}
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
    >
      <FlatList
        ref={listRef}
        data={messages}
        renderItem={renderMessage}
        keyExtractor={(item) => item.id}
        style={styles.messageList}
        contentContainerStyle={styles.messageListContent}
        ListFooterComponent={renderFooter}
        onContentSizeChange={() => listRef.current?.scrollToEnd({ animated: true })}
      />
      <View style={styles.inputContainer}>
        <TextInput
          style={styles.input}
          value={inputText}
          onChangeText={setInputText}
          placeholder={templates.length > 0 ? '输入消息，或使用上方模板...' : '输入消息...'}
        />
        <TouchableOpacity
          style={[styles.sendButton, !inputText.trim() && styles.sendButtonDisabled]}
          onPress={handleSend}
          disabled={!inputText.trim()}
        >
          <Text style={styles.sendText}>发送</Text>
        </TouchableOpacity>
      </View>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  messageList: { flex: 1 },
  messageListContent: { padding: 16, paddingBottom: 24 },
  message: { maxWidth: '82%', padding: 12, borderRadius: 18, marginBottom: 10 },
  customerMessage: {
    alignSelf: 'flex-start',
    backgroundColor: '#fff',
    borderWidth: 1,
    borderColor: '#F1E4CF',
    ...xianyuShadow,
  },
  aiMessage: {
    alignSelf: 'flex-end',
    backgroundColor: '#FFF1DA',
    borderWidth: 1,
    borderColor: '#FFD488',
  },
  messageSender: { fontSize: 12, color: xianyuColors.textMuted, marginBottom: 6 },
  messageSenderAi: { fontSize: 12, color: xianyuColors.primaryDeep, marginBottom: 6, textAlign: 'right' },
  messageText: { fontSize: 15, lineHeight: 22 },
  customerMessageText: { color: xianyuColors.text },
  aiMessageText: { color: '#7A3C12' },
  time: { fontSize: 11, color: xianyuColors.textMuted, marginTop: 4 },
  footerPanels: { gap: 12, marginTop: 8 },
  aiCard: {
    backgroundColor: xianyuColors.primaryWash,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    borderRadius: 22,
    ...xianyuShadow,
  },
  liveCard: {
    backgroundColor: '#FFF9EC',
    borderWidth: 1,
    borderColor: '#F6E6CA',
    borderRadius: 22,
    ...xianyuShadow,
  },
  aiHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: 8 },
  aiTitle: { fontWeight: '900', color: xianyuColors.primaryDeep, fontSize: 15 },
  liveTitle: { fontWeight: '900', color: xianyuColors.text, fontSize: 15 },
  statusChip: { backgroundColor: '#E8F5E9' },
  manualReviewChip: { backgroundColor: '#FFF3E0' },
  cardDivider: { marginVertical: 12 },
  metaText: { fontSize: 13, color: xianyuColors.textMuted, marginBottom: 4 },
  manualReviewBox: {
    backgroundColor: '#FFF8E1',
    borderRadius: 10,
    padding: 12,
    marginBottom: 12,
  },
  manualReviewTitle: { fontSize: 13, fontWeight: '700', color: '#B26A00', marginBottom: 4 },
  manualReviewText: { fontSize: 14, color: '#7A4B00', marginBottom: 4 },
  manualReviewHint: { fontSize: 12, color: '#8A6D3B', lineHeight: 18 },
  recommendLabel: { fontSize: 14, fontWeight: '700', color: xianyuColors.text, marginTop: 8, marginBottom: 8 },
  aiText: { fontSize: 14, color: xianyuColors.text, lineHeight: 22 },
  workflowBox: {
    marginTop: 12,
    padding: 12,
    borderRadius: 14,
    backgroundColor: '#FFF8EA',
    borderWidth: 1,
    borderColor: '#F4D9A6',
  },
  workflowTitle: { fontSize: 13, fontWeight: '800', color: xianyuColors.text, marginBottom: 8 },
  workflowRow: { flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 8 },
  workflowChip: { backgroundColor: '#FFE7B0' },
  workflowText: { flex: 1, fontSize: 12, color: xianyuColors.textMuted, lineHeight: 18 },
  aiActions: { flexDirection: 'row', gap: 12, marginTop: 16 },
  aiButton: { backgroundColor: '#FF6B35' },
  tagRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 },
  templateCard: {
    backgroundColor: '#fff',
    borderWidth: 1,
    borderColor: '#F6E6CA',
    borderRadius: 22,
    ...xianyuShadow,
  },
  templateTitle: { fontSize: 15, fontWeight: '900', color: xianyuColors.text },
  templateRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  templateChip: { marginRight: 8, marginBottom: 8 },
  inputContainer: {
    flexDirection: 'row',
    padding: 12,
    borderTopWidth: 1,
    borderTopColor: '#F1E4CF',
    backgroundColor: xianyuColors.surface,
  },
  input: {
    flex: 1,
    borderWidth: 1,
    borderColor: '#E7D2AF',
    borderRadius: 20,
    paddingHorizontal: 16,
    paddingVertical: 8,
    marginRight: 12,
    backgroundColor: '#fff',
  },
  sendButton: { backgroundColor: '#FF6B35', paddingHorizontal: 24, borderRadius: 20, justifyContent: 'center' },
  sendButtonDisabled: { backgroundColor: '#D0D5DD' },
  sendText: { color: '#fff', fontWeight: 'bold' },
});
