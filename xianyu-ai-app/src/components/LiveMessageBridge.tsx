import React from 'react';
import { Platform, StyleSheet, Vibration } from 'react-native';
import { Snackbar } from 'react-native-paper';
import { useDispatch } from 'react-redux';
import client from '../api/client';
import { fetchConversations } from '../store/messageSlice';
import { useSession } from '../context/SessionContext';
import { deriveServerOrigin } from '../lib/selfHostStorage';
import { ConversationNotificationEvent, emitConversationNotification } from '../lib/liveEvents';
import { xianyuColors } from '../theme/xianyuTheme';

interface NotificationConfig {
  sound_enabled?: boolean;
  vibration_enabled?: boolean;
  quiet_hours_enabled?: boolean;
  quiet_hours_start?: string;
  quiet_hours_end?: string;
}

function buildWebSocketUrl(apiBaseUrl: string, username: string) {
  const origin = deriveServerOrigin(apiBaseUrl);
  const protocol = origin.startsWith('https://') ? 'wss://' : 'ws://';
  const host = origin.replace(/^https?:\/\//, '');
  return `${protocol}${host}/ws/${encodeURIComponent(username)}`;
}

function parseTimeParts(value?: string) {
  if (!value) {
    return null;
  }
  const match = /^(\d{1,2}):(\d{2})$/.exec(value.trim());
  if (!match) {
    return null;
  }
  return {
    hour: Number(match[1]),
    minute: Number(match[2]),
  };
}

function isQuietHours(config: NotificationConfig | null) {
  if (!config?.quiet_hours_enabled) {
    return false;
  }
  const start = parseTimeParts(config.quiet_hours_start);
  const end = parseTimeParts(config.quiet_hours_end);
  if (!start || !end) {
    return false;
  }

  const now = new Date();
  const nowMinutes = now.getHours() * 60 + now.getMinutes();
  const startMinutes = start.hour * 60 + start.minute;
  const endMinutes = end.hour * 60 + end.minute;

  if (startMinutes === endMinutes) {
    return false;
  }
  if (startMinutes < endMinutes) {
    return nowMinutes >= startMinutes && nowMinutes < endMinutes;
  }
  return nowMinutes >= startMinutes || nowMinutes < endMinutes;
}

export default function LiveMessageBridge() {
  const dispatch = useDispatch();
  const { apiBaseUrl, username } = useSession();
  const socketRef = React.useRef<WebSocket | null>(null);
  const reconnectTimerRef = React.useRef<ReturnType<typeof setTimeout> | null>(null);
  const pingTimerRef = React.useRef<ReturnType<typeof setInterval> | null>(null);
  const notificationConfigRef = React.useRef<NotificationConfig | null>(null);
  const [snackbarText, setSnackbarText] = React.useState('');
  const [snackbarVisible, setSnackbarVisible] = React.useState(false);

  const clearTimers = React.useCallback(() => {
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
    if (pingTimerRef.current) {
      clearInterval(pingTimerRef.current);
      pingTimerRef.current = null;
    }
  }, []);

  const loadNotificationConfig = React.useCallback(async () => {
    try {
      notificationConfigRef.current = await client.get<NotificationConfig>('/config/notification');
    } catch (error) {
      console.error('加载通知配置失败', error);
      notificationConfigRef.current = null;
    }
  }, []);

  const handleConversationNotification = React.useCallback(
    async (event: ConversationNotificationEvent) => {
      emitConversationNotification(event);
      dispatch(fetchConversations() as any);

      if (!notificationConfigRef.current) {
        await loadNotificationConfig();
      }

      const quiet = isQuietHours(notificationConfigRef.current);
      if (!quiet && notificationConfigRef.current?.vibration_enabled !== false && Platform.OS !== 'web') {
        Vibration.vibrate([0, 120, 60, 120]);
      }

      const customerName = event.conversation?.customer_name || '新客户';
      const content = event.message?.content || '你有一条新消息';
      setSnackbarText(`${customerName}：${content}`);
      setSnackbarVisible(true);
    },
    [dispatch, loadNotificationConfig]
  );

  React.useEffect(() => {
    loadNotificationConfig().catch((error) => {
      console.error('初始化通知配置失败', error);
    });
  }, [loadNotificationConfig]);

  React.useEffect(() => {
    if (!apiBaseUrl || !username) {
      clearTimers();
      if (socketRef.current) {
        socketRef.current.close();
        socketRef.current = null;
      }
      return undefined;
    }

    let cancelled = false;

    const connect = () => {
      if (cancelled) {
        return;
      }

      const socket = new WebSocket(buildWebSocketUrl(apiBaseUrl, username));
      socketRef.current = socket;

      socket.onopen = () => {
        clearTimers();
        pingTimerRef.current = setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: 'ping' }));
          }
        }, 20000);
      };

      socket.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload?.type === 'conversation_notification') {
            handleConversationNotification(payload).catch((error) => {
              console.error('处理会话提醒失败', error);
            });
          }
        } catch (error) {
          console.error('解析实时消息失败', error);
        }
      };

      socket.onclose = () => {
        clearTimers();
        if (!cancelled) {
          reconnectTimerRef.current = setTimeout(connect, 3000);
        }
      };

      socket.onerror = () => {
        socket.close();
      };
    };

    connect();

    return () => {
      cancelled = true;
      clearTimers();
      if (socketRef.current) {
        socketRef.current.close();
        socketRef.current = null;
      }
    };
  }, [apiBaseUrl, clearTimers, handleConversationNotification, username]);

  return (
    <Snackbar
      visible={snackbarVisible}
      onDismiss={() => setSnackbarVisible(false)}
      duration={4000}
      style={styles.snackbar}
    >
      {snackbarText}
    </Snackbar>
  );
}

const styles = StyleSheet.create({
  snackbar: {
    backgroundColor: xianyuColors.primaryDeep,
    marginBottom: 72,
  },
});
