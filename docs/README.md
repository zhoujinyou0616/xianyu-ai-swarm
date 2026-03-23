# 闲鱼 AI 客服系统 - 文档中心

> 更新时间：2026-03-24  
> 项目路径：`/Users/eugene/ownerspace/xianyu-ai-swarm/`

---

## 📚 文档目录结构

```
docs/
├── archive/             # 📦 历史过程文档与归档资料
├── design/              # 🎨 UI 设计文档
│   ├── XIANYU-UI-DESIGN-SPEC.md          # UI 设计规范（26KB）
│   ├── XIANYU-ANDROID-APP-DESIGN.md      # Android App 开发方案
│   └── .impeccable-xianyu.md             # 设计上下文（基于 AirMail）
│
├── preview/             # 📱 HTML 预览
│   ├── XIANYU-UI-PREVIEW.html            # 基础预览（4个主页面）
│   ├── XIANYU-UI-PREVIEW-FULL.html       # 完整预览（14个页面）⭐
│   └── XIANYU-UI-STYLES.css              # CSS 样式代码
│
├── self-hosted/         # 🏢 商家自托管交付方案
│   └── SELF-HOSTED-DEPLOYMENT.md         # 自托管架构、安装和风险评估
│
└── setup/               # ⚙️ 环境搭建
    ├── REACT-NATIVE-SETUP-GUIDE.md       # React Native 环境指南
    └── ANDROID-ENV-SETUP.sh              # Android 环境配置脚本
```

---

## 🎨 设计文档

### UI 设计规范
**文件：** `design/XIANYU-UI-DESIGN-SPEC.md`

- 设计系统变量（颜色/字体/间距）
- 组件库（按钮/输入框/卡片/徽章）
- 页面布局（消息/商品/客户/我的）
- 交互流程图
- AI 建议组件设计

### Android App 开发方案
**文件：** `design/XIANYU-ANDROID-APP-DESIGN.md`

- 技术栈选择（React Native + TypeScript）
- 核心功能模块
- 数据流架构
- 开发计划（10天）
- 技术选型说明

---

## 📱 HTML 预览

### 完整预览（推荐）⭐
**文件：** `preview/XIANYU-UI-PREVIEW-FULL.html`

**包含页面（14个）：**
1. 启动页
2. 登录页
3. 消息中心
4. 消息详情
5. 商品管理
6. 商品详情
7. 添加商品
8. 客户管理
9. 客户详情
10. 我的页面
11. AI 配置
12. 通知设置
13. 消息模板
14. 议价策略

**查看方式：**
```bash
open docs/preview/XIANYU-UI-PREVIEW-FULL.html
```

### 基础预览
**文件：** `preview/XIANYU-UI-PREVIEW.html`

包含 4 个主页面（消息/商品/客户/我的）

---

## ⚙️ 环境搭建

### React Native 环境指南
**文件：** `setup/REACT-NATIVE-SETUP-GUIDE.md`

- Node.js 安装
- React Native CLI 安装
- Android Studio 配置
- 环境变量设置
- 项目初始化步骤

### Android 环境配置脚本
**文件：** `setup/ANDROID-ENV-SETUP.sh`

一键安装脚本（待完善）

---

## 🚀 快速开始

### 1. 查看 UI 设计
```bash
# 浏览器打开完整预览
open /Users/eugene/ownerspace/xianyu-ai-swarm/docs/preview/XIANYU-UI-PREVIEW-FULL.html
```

### 2. 搭建开发环境
```bash
# 查看环境搭建指南
cat /Users/eugene/ownerspace/xianyu-ai-swarm/docs/setup/REACT-NATIVE-SETUP-GUIDE.md
```

### 3. 开始开发
```bash
# 商家端
cd xianyu-ai-app
yarn install
yarn start
```

---

## 📊 项目状态

| 模块 | 状态 | 进度 |
|------|------|------|
| 后端 API | ✅ 可运行 | 100% |
| Expo 商家端 | ✅ 可运行 | 100% |
| Web 管理端 | ✅ 可运行 | 100% |
| UI 设计规范 | ✅ 完成 | 100% |
| HTML 预览 | ✅ 完成 | 100% |
| 历史归档文档 | ✅ 已整理 | 100% |

---

## 🎯 下一步

1. **设计评审** - 查看 HTML 预览，确认 UI 设计
2. **功能验收** - 对照 App 与接口确认功能范围
3. **部署 staging** - 提供公网访问地址给验收人员
4. **沉淀文档** - 输出对外演示说明和测试清单

---

## 📞 相关链接

- **项目根目录：** `/Users/eugene/ownerspace/xianyu-ai-swarm/`
- **后端代码：** `/Users/eugene/ownerspace/xianyu-ai-swarm/backend/`
- **Agent 代码：** `/Users/eugene/ownerspace/xianyu-ai-swarm/agents/`
- **历史文档归档：** `/Users/eugene/ownerspace/xianyu-ai-swarm/docs/archive/`

---

*文档维护：AutoClaw 🦞*
