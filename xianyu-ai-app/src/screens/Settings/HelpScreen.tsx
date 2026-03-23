import React from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { Card } from 'react-native-paper';

const faqs = [
  {
    question: '如何添加商品？',
    answer: '在商品管理页面点击右上角的新增按钮，填写商品信息并上传图片即可添加商品。',
  },
  {
    question: 'AI 自动回复是如何工作的？',
    answer: '开启后系统会结合客户消息、客户画像和商品信息生成回复建议。当前版本以建议回复和配置入口为主。',
  },
  {
    question: '如何设置议价策略？',
    answer: '在“我的 > 议价策略”中，可以设置不同客户等级的折扣上限、议价轮次限制等规则。',
  },
  {
    question: '如何接收通知？',
    answer: '在“我的 > 通知设置”中，可以开启新订单、VIP 消息、库存不足等提醒，并设置免打扰时段。',
  },
];

export default function HelpScreen() {
  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      {faqs.map((item) => (
        <Card key={item.question} style={styles.card}>
          <Card.Content>
            <Text style={styles.question}>{item.question}</Text>
            <Text style={styles.answer}>{item.answer}</Text>
          </Card.Content>
        </Card>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f5f5f5' },
  content: { padding: 16 },
  card: { marginBottom: 12, borderRadius: 12 },
  question: { fontSize: 16, fontWeight: 'bold', marginBottom: 8, color: '#222' },
  answer: { fontSize: 14, lineHeight: 22, color: '#666' },
});
