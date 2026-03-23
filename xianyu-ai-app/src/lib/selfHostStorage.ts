import AsyncStorage from '@react-native-async-storage/async-storage';

const API_BASE_URL_KEY = 'xianyu:selfhost:apiBaseUrl';
const AUTH_TOKEN_KEY = 'xianyu:selfhost:authToken';
const USERNAME_KEY = 'xianyu:selfhost:username';

export const DEFAULT_API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL ?? 'http://localhost:13000/api/v1';

export function normalizeApiBaseUrl(input: string): string {
  const trimmed = input.trim().replace(/\/+$/, '');
  if (!trimmed) {
    return DEFAULT_API_BASE_URL;
  }

  if (/\/api\/v1$/i.test(trimmed)) {
    return trimmed;
  }
  if (/\/api$/i.test(trimmed)) {
    return `${trimmed}/v1`;
  }
  return `${trimmed}/api/v1`;
}

export function deriveServerOrigin(apiBaseUrl: string): string {
  return apiBaseUrl.replace(/\/api\/v1\/?$/i, '');
}

export function deriveHealthUrl(apiBaseUrl: string): string {
  return `${deriveServerOrigin(apiBaseUrl)}/health`;
}

export async function getStoredApiBaseUrl(): Promise<string | null> {
  return AsyncStorage.getItem(API_BASE_URL_KEY);
}

export async function setStoredApiBaseUrl(value: string): Promise<void> {
  await AsyncStorage.setItem(API_BASE_URL_KEY, normalizeApiBaseUrl(value));
}

export async function clearStoredApiBaseUrl(): Promise<void> {
  await AsyncStorage.removeItem(API_BASE_URL_KEY);
}

export async function getStoredAuthToken(): Promise<string | null> {
  return AsyncStorage.getItem(AUTH_TOKEN_KEY);
}

export async function setStoredAuthToken(value: string): Promise<void> {
  await AsyncStorage.setItem(AUTH_TOKEN_KEY, value);
}

export async function clearStoredAuthToken(): Promise<void> {
  await AsyncStorage.removeItem(AUTH_TOKEN_KEY);
}

export async function getStoredUsername(): Promise<string | null> {
  return AsyncStorage.getItem(USERNAME_KEY);
}

export async function setStoredUsername(value: string): Promise<void> {
  await AsyncStorage.setItem(USERNAME_KEY, value);
}

export async function clearStoredSession(): Promise<void> {
  await Promise.all([
    AsyncStorage.removeItem(AUTH_TOKEN_KEY),
    AsyncStorage.removeItem(USERNAME_KEY),
  ]);
}
