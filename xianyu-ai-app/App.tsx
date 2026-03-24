import React from 'react';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { Provider } from 'react-redux';
import { PaperProvider } from 'react-native-paper';
import AppNavigator from './src/navigation/AppNavigator';
import SelfHostedLoginScreen from './src/screens/Auth/SelfHostedLoginScreen';
import { SessionProvider } from './src/context/SessionContext';
import {
  clearStoredApiBaseUrl,
  clearStoredSession,
  DEFAULT_API_BASE_URL,
  getStoredApiBaseUrl,
  getStoredAuthToken,
  getStoredUsername,
  setStoredApiBaseUrl,
  setStoredAuthToken,
  setStoredUsername,
} from './src/lib/selfHostStorage';
import { store } from './src/store';
import { xianyuPaperTheme } from './src/theme/xianyuTheme';

const queryClient = new QueryClient();

export default function App() {
  const [booting, setBooting] = React.useState(true);
  const [apiBaseUrl, setApiBaseUrl] = React.useState<string | null>(null);
  const [token, setToken] = React.useState<string | null>(null);
  const [username, setUsername] = React.useState<string | null>(null);

  React.useEffect(() => {
    const bootstrap = async () => {
      const [savedApiBaseUrl, savedToken, savedUsername] = await Promise.all([
        getStoredApiBaseUrl(),
        getStoredAuthToken(),
        getStoredUsername(),
      ]);
      setApiBaseUrl(savedApiBaseUrl ?? DEFAULT_API_BASE_URL);
      setToken(savedToken);
      setUsername(savedUsername);
      setBooting(false);
    };

    bootstrap().catch(() => {
      setApiBaseUrl(DEFAULT_API_BASE_URL);
      setBooting(false);
    });
  }, []);

  const handleAuthenticated = async (payload: {
    apiBaseUrl: string;
    token: string;
    username: string;
  }) => {
    setApiBaseUrl(payload.apiBaseUrl);
    setToken(payload.token);
    setUsername(payload.username);
    await Promise.allSettled([
      setStoredApiBaseUrl(payload.apiBaseUrl),
      setStoredAuthToken(payload.token),
      setStoredUsername(payload.username),
    ]);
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
    return (
      <View style={styles.loading}>
        <ActivityIndicator size="large" color={xianyuPaperTheme.colors.primary} />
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
