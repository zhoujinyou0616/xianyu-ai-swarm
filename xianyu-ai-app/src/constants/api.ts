export const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL ?? 'http://192.168.3.106:13000/api/v1';

export const API_ENDPOINTS = {
  // 原有端点
  AUTH: '/auth',
  MESSAGES: '/messages',
  PRODUCTS: '/products',
  CUSTOMERS: '/customers',
  STATS: '/stats',
  CONFIG: '/config',
  
  // 新增端点
  SHIPPING: '/shipping',
  MARKETING: '/marketing',
  PROCUREMENT: '/procurement',
};

export const SHIPPING_API = {
  SELECT_COURIER: '/shipping/select-courier',
  GENERATE_LABEL: '/shipping/generate-label',
  TRACK: '/shipping/track',
};

export const MARKETING_API = {
  CREATE_MOMENT: '/marketing/create-moment',
  OPTIMIZE_PRODUCT: '/marketing/optimize-product',
  EXECUTE_PROMOTION: '/marketing/execute-promotion',
  BEST_POSTING_TIME: '/marketing/best-posting-time',
};

export const PROCUREMENT_API = {
  INVENTORY_STATUS: '/procurement/inventory-status',
  PREDICT_DEMAND: '/procurement/predict-demand',
  PURCHASE_LIST: '/procurement/purchase-list',
  OPTIMIZE_STRUCTURE: '/procurement/optimize-structure',
};
