# 闲鱼 AI 客服 App

React Native Expo 项目

## 快速启动

```bash
cd /Users/eugene/ownerspace/xianyu-ai-swarm/xianyu-ai-app

# 安装依赖
npm install

# 启动开发服务器
npm start

# 运行 Android
npm run android

# 运行 iOS
npm run ios
```

## 项目结构

```
src/
├── api/           # API 请求
│   ├── client.ts  # Axios 封装
│   └── message.ts # 消息 API
├── components/    # 通用组件
├── constants/     # 常量
│   └── api.ts     # API 端点
├── navigation/    # 导航
│   └── AppNavigator.tsx
├── screens/       # 页面
│   ├── Message/   # 消息中心
│   ├── Product/   # 商品管理
│   ├── Customer/  # 客户管理
│   ├── Stats/     # 数据统计
│   └── Settings/  # 设置
├── store/         # Redux Store
│   ├── index.ts
│   └── messageSlice.ts
├── hooks/         # 自定义 Hooks
├── types/         # TypeScript 类型
└── utils/         # 工具函数
```

## API 端点

后端 API: http://localhost:8000/api/v1

## 开发状态

- [x] 项目初始化
- [x] 导航配置
- [x] 消息中心页面
- [x] 商品管理页面
- [x] 客户管理页面
- [x] 数据统计页面
- [x] 设置页面
- [ ] WebSocket 实时通信
- [ ] 推送通知
