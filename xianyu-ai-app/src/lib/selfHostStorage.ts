import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';

const API_BASE_URL_KEY = 'xianyu:selfhost:apiBaseUrl';
const AUTH_TOKEN_KEY = 'xianyu:selfhost:authToken';
const USERNAME_KEY = 'xianyu:selfhost:username';

export const DEFAULT_API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL ?? 'http://192.168.1.23:13000/api/v1';

function canUseBrowserStorage(): boolean {
  return Platform.OS === 'web' && typeof window !== 'undefined' && !!window.localStorage;
}

async function getItem(key: string): Promise<string | null> {
  if (canUseBrowserStorage()) {
    try {
      return window.localStorage.getItem(key);
    } catch {
      return null;
    }
  }
  return AsyncStorage.getItem(key);
}

async function setItem(key: string, value: string): Promise<void> {
  if (canUseBrowserStorage()) {
    try {
      window.localStorage.setItem(key, value);
      return;
    } catch {
      return;
    }
  }
  await AsyncStorage.setItem(key, value);
}

async function removeItem(key: string): Promise<void> {
  if (canUseBrowserStorage()) {
    try {
      window.localStorage.removeItem(key);
      return;
    } catch {
      return;
    }
  }
  await AsyncStorage.removeItem(key);
}

export function normalizeApiBaseUrl(input: string): string {
  const trimmed = input.trim().replace(/\/+$/, '');
  if (!trimmed) {
    return '';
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
  return getItem(API_BASE_URL_KEY);
}

export async function setStoredApiBaseUrl(value: string): Promise<void> {
  await setItem(API_BASE_URL_KEY, normalizeApiBaseUrl(value));
}

export async function clearStoredApiBaseUrl(): Promise<void> {
  await removeItem(API_BASE_URL_KEY);
}

export async function getStoredAuthToken(): Promise<string | null> {
  return getItem(AUTH_TOKEN_KEY);
}

export async function setStoredAuthToken(value: string): Promise<void> {
  await setItem(AUTH_TOKEN_KEY, value);
}

export async function clearStoredAuthToken(): Promise<void> {
  await removeItem(AUTH_TOKEN_KEY);
}

export async function getStoredUsername(): Promise<string | null> {
  return getItem(USERNAME_KEY);
}

export async function setStoredUsername(value: string): Promise<void> {
  await setItem(USERNAME_KEY, value);
}

export async function clearStoredSession(): Promise<void> {
  await Promise.all([
    removeItem(AUTH_TOKEN_KEY),
    removeItem(USERNAME_KEY),
  ]);
}

export async function persistStoredSession(payload: {
  apiBaseUrl: string;
  token: string;
  username: string;
}): Promise<void> {
  await Promise.all([
    setStoredApiBaseUrl(payload.apiBaseUrl),
    setStoredAuthToken(payload.token),
    setStoredUsername(payload.username),
  ]);
}
