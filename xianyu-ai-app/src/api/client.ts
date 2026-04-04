import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { API_BASE_URL } from '../constants/api';
import { getStoredApiBaseUrl, getStoredAuthToken } from '../lib/selfHostStorage';

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000,
  headers: { 'Content-Type': 'application/json' },
});

client.interceptors.request.use(
  async (config: InternalAxiosRequestConfig) => {
    const [baseUrl, token] = await Promise.all([getStoredApiBaseUrl(), getStoredAuthToken()]);

    // 强制使用正确的API地址（临时修复）
    const correctBaseUrl = 'http://192.168.3.106:13000/api/v1';
    config.baseURL = correctBaseUrl;

    // 设置Authorization头
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    // 确保Content-Type正确
    if (!config.headers['Content-Type']) {
      config.headers['Content-Type'] = 'application/json';
    }

    // 调试日志（开发环境）
    if (__DEV__) {
      console.log('[API Request]', config.method?.toUpperCase(), config.baseURL + config.url);
      console.log('[Headers]', config.headers);
    }

    return config;
  },
  (error: AxiosError) => {
    // 调试日志
    if (__DEV__) {
      console.error('[API Request Error]', error.message);
    }
    return Promise.reject(error);
  }
);

// 直接返回 data
client.interceptors.response.use(
  (response) => response.data,
  (error: AxiosError) => Promise.reject(error)
);

export default client as {
  get: <T = any>(url: string) => Promise<T>;
  post: <T = any>(url: string, data?: any) => Promise<T>;
  put: <T = any>(url: string, data?: any) => Promise<T>;
  delete: <T = any>(url: string) => Promise<T>;
};
