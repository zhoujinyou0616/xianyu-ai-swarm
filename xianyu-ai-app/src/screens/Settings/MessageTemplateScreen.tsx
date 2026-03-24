import React, { useEffect, useState } from 'react';
import { Alert, ScrollView, StyleSheet, Text, View } from 'react-native';
import { Button, Card, Chip, FAB, TextInput } from 'react-native-paper';
import client from '../../api/client';

interface MessageTemplate {
  id: string;
  name: string;
  category: string;
  content: string;
  enabled?: boolean;
  tags?: string[];
}

const defaultTemplates: MessageTemplate[] = [
  {
    id: 'welcome',
    name: '欢迎语',
    category: '常用',
    content: '您好！欢迎光临小店，有什么可以帮助您的吗？所有商品均为正品，支持验货，全国包邮！',
  },
  {
    id: 'bargain',
    name: '议价回复',
    category: '议价',
    content: '感谢您的关注！作为我们的老客户，我可以给您优惠 ¥{discount}，最终价格 ¥{final_price}，您看可以吗？',
  },
  {
    id: 'stock',
    name: '库存确认',
    category: '常用',
    content: '您好！您咨询的商品还有库存，现在下单可以立即发货。需要我为您详细介绍吗？',
  },
];

export default function MessageTemplateScreen() {
  const [templates, setTemplates] = useState<MessageTemplate[]>(defaultTemplates);
  const [loading, setLoading] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftName, setDraftName] = useState('');
  const [draftCategory, setDraftCategory] = useState('常用');
  const [draftContent, setDraftContent] = useState('');

  useEffect(() => {
    loadTemplates();
  }, []);

  const loadTemplates = async () => {
    setLoading(true);
    try {
      const data = await client.get<{ templates?: MessageTemplate[] }>('/templates');
      if (Array.isArray(data.templates) && data.templates.length > 0) {
        setTemplates(data.templates);
      }
    } catch (error) {
      console.error('加载模板失败，使用本地默认模板', error);
    } finally {
      setLoading(false);
    }
  };

  const startCreate = () => {
    setEditingId('new');
    setDraftName('');
    setDraftCategory('常用');
    setDraftContent('');
  };

  const startEdit = (template: MessageTemplate) => {
    setEditingId(template.id);
    setDraftName(template.name);
    setDraftCategory(template.category);
    setDraftContent(template.content);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setDraftName('');
    setDraftCategory('常用');
    setDraftContent('');
  };

  const saveTemplate = async () => {
    if (!draftName.trim() || !draftContent.trim()) {
      Alert.alert('提示', '模板名称和内容不能为空');
      return;
    }

    const payload = {
      name: draftName.trim(),
      category: draftCategory.trim() || '常用',
      content: draftContent.trim(),
    };

    try {
      if (editingId === 'new') {
        const data = await client.post<{ template?: MessageTemplate }>('/templates', payload);
        if (data.template) {
          setTemplates((current) => [data.template as MessageTemplate, ...current]);
        } else {
          setTemplates((current) => [{ id: `${Date.now()}`, ...payload }, ...current]);
        }
      } else if (editingId) {
        const data = await client.put<{ template?: MessageTemplate }>(`/templates/${editingId}`, payload);
        setTemplates((current) =>
          current.map((item) => (item.id === editingId ? (data.template as MessageTemplate) ?? { id: editingId, ...payload } : item))
        );
      }

      cancelEdit();
    } catch (error) {
      console.error('保存模板失败', error);
      Alert.alert('提示', '保存失败，请稍后重试');
    }
  };

  const useTemplate = (template: MessageTemplate) => {
    Alert.alert('模板内容', template.content);
  };

  return (
    <View style={styles.container}>
      <ScrollView
        contentContainerStyle={styles.content}
        keyboardShouldPersistTaps="handled"
        keyboardDismissMode="on-drag"
      >
        {editingId && (
          <Card style={styles.editorCard}>
            <Card.Content>
              <Text style={styles.sectionTitle}>{editingId === 'new' ? '新增模板' : '编辑模板'}</Text>
              <TextInput
                mode="outlined"
                label="模板名称"
                value={draftName}
                onChangeText={setDraftName}
                style={styles.input}
              />
              <TextInput
                mode="outlined"
                label="分类"
                value={draftCategory}
                onChangeText={setDraftCategory}
                style={styles.input}
              />
              <TextInput
                mode="outlined"
                label="模板内容"
                value={draftContent}
                onChangeText={setDraftContent}
                multiline
                numberOfLines={4}
                style={styles.input}
              />
              <View style={styles.editorActions}>
                <Button mode="outlined" onPress={cancelEdit}>取消</Button>
                <Button mode="contained" onPress={saveTemplate}>保存</Button>
              </View>
            </Card.Content>
          </Card>
        )}

        {templates.map((template) => (
          <Card key={template.id} style={styles.card}>
            <Card.Content>
              <View style={styles.cardHeader}>
                <Text style={styles.name}>{template.name}</Text>
                <Chip compact>{template.category}</Chip>
              </View>
              <Text style={styles.contentText}>{template.content}</Text>
              <View style={styles.actions}>
                <Button mode="outlined" onPress={() => startEdit(template)}>编辑</Button>
                <Button mode="contained" onPress={() => useTemplate(template)}>使用</Button>
              </View>
            </Card.Content>
          </Card>
        ))}
      </ScrollView>
      <FAB icon="plus" style={styles.fab} loading={loading} onPress={startCreate} />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: '#f5f5f5' },
  content: { padding: 16, paddingBottom: 96 },
  editorCard: { marginBottom: 16, borderRadius: 12 },
  sectionTitle: { fontSize: 18, fontWeight: 'bold', marginBottom: 12 },
  input: { marginBottom: 12, backgroundColor: '#fff' },
  editorActions: { flexDirection: 'row', justifyContent: 'flex-end', gap: 12 },
  card: { marginBottom: 12, borderRadius: 12 },
  cardHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 },
  name: { fontSize: 17, fontWeight: 'bold' },
  contentText: { fontSize: 14, color: '#444', lineHeight: 22 },
  actions: { flexDirection: 'row', justifyContent: 'flex-end', gap: 12, marginTop: 16 },
  fab: { position: 'absolute', right: 16, bottom: 16, backgroundColor: '#FF6B35' },
});
