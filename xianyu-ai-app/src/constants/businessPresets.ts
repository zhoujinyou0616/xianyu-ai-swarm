export interface PresetAIConfig {
  business_preset: string;
  response_style: 'formal' | 'friendly' | 'casual';
  response_delay: number;
  seller_signature: string;
  shipping_commitment: string;
  service_commitment: string;
  manual_review_refund: boolean;
  manual_review_quality: boolean;
  manual_review_abuse: boolean;
}

export interface PresetNegotiationConfig {
  enabled: boolean;
  vip_discount: number;
  regular_discount: number;
  new_discount: number;
  max_rounds: number;
  min_amount: number;
  low_price_action: string;
}

export interface BusinessPreset {
  key: string;
  name: string;
  description: string;
  ai: PresetAIConfig;
  negotiation: PresetNegotiationConfig;
}

export const BUSINESS_PRESETS: BusinessPreset[] = [
  {
    key: 'digital_3c',
    name: '数码 3C',
    description: '适合手机、电脑、耳机等高客单价商品，重视验货与成交效率。',
    ai: {
      business_preset: 'digital_3c',
      response_style: 'formal',
      response_delay: 30,
      seller_signature: '数码店主',
      shipping_commitment: '当天 18:00 前付款可发货',
      service_commitment: '支持验货，有问题及时处理',
      manual_review_refund: true,
      manual_review_quality: true,
      manual_review_abuse: true,
    },
    negotiation: {
      enabled: true,
      vip_discount: 12,
      regular_discount: 8,
      new_discount: 3,
      max_rounds: 2,
      min_amount: 100,
      low_price_action: 'manual_review',
    },
  },
  {
    key: 'fashion_lifestyle',
    name: '服饰鞋包',
    description: '适合鞋服箱包、轻奢配饰，强调亲切沟通和适度议价。',
    ai: {
      business_preset: 'fashion_lifestyle',
      response_style: 'friendly',
      response_delay: 2,
      seller_signature: '穿搭卖家',
      shipping_commitment: '24 小时内发货',
      service_commitment: '成色如实描述，支持收货核验',
      manual_review_refund: true,
      manual_review_quality: true,
      manual_review_abuse: true,
    },
    negotiation: {
      enabled: true,
      vip_discount: 15,
      regular_discount: 10,
      new_discount: 5,
      max_rounds: 3,
      min_amount: 50,
      low_price_action: 'lowest_offer',
    },
  },
  {
    key: 'home_value',
    name: '家居百货',
    description: '适合低客单快周转商品，响应更快，允许更多自动处理。',
    ai: {
      business_preset: 'home_value',
      response_style: 'casual',
      response_delay: 2,
      seller_signature: '百货掌柜',
      shipping_commitment: '有货当天发，默认包邮',
      service_commitment: '支持破损补寄，售后及时响应',
      manual_review_refund: true,
      manual_review_quality: false,
      manual_review_abuse: true,
    },
    negotiation: {
      enabled: true,
      vip_discount: 10,
      regular_discount: 6,
      new_discount: 3,
      max_rounds: 2,
      min_amount: 20,
      low_price_action: 'stop',
    },
  },
];

export const getBusinessPreset = (key?: string | null) =>
  BUSINESS_PRESETS.find((preset) => preset.key === key) ?? BUSINESS_PRESETS[0];
