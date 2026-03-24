import React, { useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { Button, Card, Chip, TextInput } from 'react-native-paper';
import client from '../../api/client';
import { xianyuColors, xianyuShadow } from '../../theme/xianyuTheme';

interface CopilotResponse {
  command: string;
  mode: 'llm' | 'heuristic';
  answer: string;
  facts: string[];
  suggested_actions: string[];
  provider?: string | null;
  model_id?: string | null;
}

const quickCommands = [
  '帮我总结今天最值得跟进的客户',
  '分析为什么这类消息应该转人工',
  '给我 3 条能直接发给客户的成交话术',
  '现在最该补货的商品有哪些',
];

export default function CopilotScreen() {
  const [command, setCommand] = useState(quickCommands[0]);
  const [result, setResult] = useState<CopilotResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const runCommand = async (nextCommand = command) => {
    if (!nextCommand.trim()) {
      return;
    }
    setLoading(true);
    try {
      const data = await client.post<CopilotResponse>('/copilot/command', {
        command: nextCommand.trim(),
      });
      setResult(data);
      setCommand(nextCommand);
    } catch (error) {
      console.error('执行 Copilot 指令失败', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <ScrollView style={styles.container} contentContainerStyle={styles.content}>
      <Card style={styles.heroCard}>
        <Card.Content>
          <Text style={styles.eyebrow}>商家 Copilot</Text>
          <Text style={styles.title}>直接用一句话指挥系统</Text>
          <Text style={styles.subtitle}>
            适合问经营重点、客户跟进、补货建议、转人工原因和成交话术。
          </Text>
        </Card.Content>
      </Card>

      <Card style={styles.card}>
        <Card.Content>
          <Text style={styles.sectionTitle}>输入指令</Text>
          <TextInput
            mode="outlined"
            label="你想让系统帮你做什么"
            value={command}
            onChangeText={setCommand}
            multiline
            style={styles.input}
          />
          <View style={styles.quickRow}>
            {quickCommands.map((item) => (
              <Chip key={item} style={styles.quickChip} onPress={() => runCommand(item)}>
                {item}
              </Chip>
            ))}
          </View>
          <Button mode="contained" onPress={() => runCommand()} loading={loading} style={styles.primaryButton}>
            运行商家指令
          </Button>
        </Card.Content>
      </Card>

      {result && (
        <>
          <Card style={styles.card}>
            <Card.Content>
              <View style={styles.resultHeader}>
                <Text style={styles.sectionTitle}>Copilot 回复</Text>
                <Chip compact style={styles.modeChip}>
                  {result.mode === 'llm' ? '模型推理' : '本地推断'}
                </Chip>
              </View>
              <Text style={styles.answerText}>{result.answer}</Text>
              {result.provider && (
                <Text style={styles.helperText}>
                  当前模型：{result.provider} / {result.model_id}
                </Text>
              )}
            </Card.Content>
          </Card>

          <Card style={styles.card}>
            <Card.Content>
              <Text style={styles.sectionTitle}>系统依据</Text>
              {result.facts.map((item) => (
                <Text key={item} style={styles.factText}>
                  • {item}
                </Text>
              ))}
            </Card.Content>
          </Card>

          <Card style={styles.card}>
            <Card.Content>
              <Text style={styles.sectionTitle}>建议动作</Text>
              {result.suggested_actions.map((item) => (
                <Text key={item} style={styles.factText}>
                  • {item}
                </Text>
              ))}
            </Card.Content>
          </Card>
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: xianyuColors.background },
  content: { padding: 16, paddingBottom: 32 },
  heroCard: {
    marginBottom: 16,
    borderRadius: 24,
    backgroundColor: xianyuColors.primaryWash,
    borderWidth: 1,
    borderColor: '#F4D9A6',
    ...xianyuShadow,
  },
  card: {
    marginBottom: 16,
    borderRadius: 24,
    backgroundColor: xianyuColors.card,
    borderWidth: 1,
    borderColor: '#F6E6CA',
    ...xianyuShadow,
  },
  eyebrow: { fontSize: 12, fontWeight: '900', color: xianyuColors.primaryDeep, marginBottom: 6 },
  title: { fontSize: 24, fontWeight: '900', color: xianyuColors.text },
  subtitle: { marginTop: 8, color: xianyuColors.textMuted, lineHeight: 20 },
  sectionTitle: { fontSize: 16, fontWeight: '900', color: xianyuColors.text, marginBottom: 12 },
  input: { backgroundColor: '#fff', marginBottom: 12 },
  quickRow: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 12 },
  quickChip: { marginRight: 8, marginBottom: 8 },
  primaryButton: { borderRadius: 14, backgroundColor: xianyuColors.primaryDeep },
  resultHeader: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 },
  modeChip: { backgroundColor: '#FFF0C2' },
  answerText: { fontSize: 14, lineHeight: 24, color: xianyuColors.text },
  factText: { fontSize: 13, lineHeight: 20, color: xianyuColors.textMuted, marginBottom: 6 },
  helperText: { fontSize: 12, color: xianyuColors.textMuted, marginTop: 10 },
});
