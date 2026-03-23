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
    config.baseURL = baseUrl ?? API_BASE_URL;
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error: AxiosError) => Promise.reject(error)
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
