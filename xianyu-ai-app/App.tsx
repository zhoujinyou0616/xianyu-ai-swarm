import React from 'react';
import { ActivityIndicator, StyleSheet, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Provider } from 'react-redux';
import { PaperProvider } from 'react-native-paper';
import AppNavigator from './src/navigation/AppNavigator';
import SelfHostedLoginScreen from './src/screens/Auth/SelfHostedLoginScreen';
// import LiveMessageBridge from './src/components/LiveMessageBridge';
import { SessionProvider } from './src/context/SessionContext';
import {
  clearStoredApiBaseUrl,
  clearStoredSession,
  DEFAULT_API_BASE_URL,
  getStoredApiBaseUrl,
  getStoredAuthToken,
  getStoredUsername,
  persistStoredSession,
} from './src/lib/selfHostStorage';
import { store } from './src/store';
import { xianyuPaperTheme } from './src/theme/xianyuTheme';

const queryClient = new QueryClient();

export default function App() {
  const [booting, setBooting] = React.useState(true);
  const [apiBaseUrl, setApiBaseUrl] = React.useState<string | null>(null);
  const [token, setToken] = React.useState<string | null>(null);
  const [username, setUsername] = React.useState<string | null>(null);
  const [updateCounter, setUpdateCounter] = React.useState(0);

  React.useEffect(() => {
    const bootstrap = async () => {
      try {
        console.log('[App] 开始启动流程...');
        const [savedApiBaseUrl, savedToken, savedUsername] = await Promise.all([
          getStoredApiBaseUrl(),
          getStoredAuthToken(),
          getStoredUsername(),
        ]);
        console.log('[App] 存储数据:', { savedApiBaseUrl, savedToken: !!savedToken, savedUsername });
        setApiBaseUrl(savedApiBaseUrl ?? DEFAULT_API_BASE_URL);
        setToken(savedToken);
        setUsername(savedUsername);
        console.log('[App] 启动完成，设置booting为false');
        setBooting(false);
      } catch (error) {
        console.error('[App] 启动失败:', error);
        setApiBaseUrl(DEFAULT_API_BASE_URL);
        console.log('[App] 使用默认API地址，设置booting为false');
        setBooting(false);
      }
    };

    console.log('[App] 调用bootstrap函数...');
    bootstrap().catch((error) => {
      console.error('[App] Bootstrap异常:', error);
      setApiBaseUrl(DEFAULT_API_BASE_URL);
      setBooting(false);
    });
  }, []);

  const handleAuthenticated = async (payload: {
    apiBaseUrl: string;
    token: string;
    username: string;
  }) => {
    console.log('🔐 Login successful, saving session:', payload);

    // 先保存到 AsyncStorage，确保持久化
    try {
      await persistStoredSession(payload);
      console.log('✅ Session persisted successfully');
    } catch (error) {
      console.error('❌ Failed to persist session:', error);
      // 即使保存失败，也继续登录流程
    }

    // 然后再更新 state - 确保使用最新的值
    console.log('🔄 Updating app state...');
    setApiBaseUrl(payload.apiBaseUrl);
    setToken(payload.token);
    setUsername(payload.username);

    // 强制重新渲染
    setUpdateCounter(prev => prev + 1);

    console.log('✅ Authentication complete, token:', payload.token ? 'SET' : 'NULL');
  };

  const handleSignOut = async () => {
    await clearStoredSession();
    setToken(null);
    setUsername(null);
  };

  const handleResetConnection = async () => {
    await Promise.all([clearStoredSession(), clearStoredApiBaseUrl()]);
    setToken(null);
    setUsername(null);
    setApiBaseUrl(null);
  };

  if (booting) {
    console.log('[App] 显示启动画面...');
    return (
      <View style={styles.loading}>
        <ActivityIndicator size="large" color={xianyuPaperTheme.colors.primary} />
        <Text style={{ marginTop: 16, color: xianyuPaperTheme.colors.textMuted }}>
          正在加载...
        </Text>
      </View>
    );
  }

  return (
    <Provider store={store}>
      <QueryClientProvider client={queryClient}>
        <PaperProvider theme={xianyuPaperTheme}>
          <SafeAreaProvider>
            <StatusBar style="dark" />
            <SessionProvider
              value={{
                apiBaseUrl,
                token,
                username,
                signOut: handleSignOut,
                resetConnection: handleResetConnection,
              }}
            >
              {token ? (
                <AppNavigator />
              ) : (
                <SelfHostedLoginScreen
                  initialApiBaseUrl={apiBaseUrl}
                  onAuthenticated={handleAuthenticated}
                />
              )}
            </SessionProvider>
          </SafeAreaProvider>
        </PaperProvider>
      </QueryClientProvider>
    </Provider>
  );
}

const styles = StyleSheet.create({
  loading: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: xianyuPaperTheme.colors.background,
  },
});
