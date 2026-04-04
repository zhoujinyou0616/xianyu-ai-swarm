# Task: 移动端消息同步和发送UI

> 负责人: frontend-dev
> 状态: IN_PROGRESS
> 创建: 2026-03-26

## 范围和目标

实现完整的移动端消息管理界面，包括：
1. **消息列表增强** - 改进现有 MessageListScreen 的交互和视觉效果
2. **消息详情页增强** - 改进 MessageDetailScreen 的消息发送、AI建议展示
3. **AI配置界面优化** - 增强现有 AIConfigScreen 的用户体验

## 验收标准

- [ ] 消息列表支持下拉刷新和实时同步状态显示
- [ ] 消息详情页支持发送消息、使用AI建议、快速模板
- [ ] AI配置界面支持所有配置项的编辑和保存
- [ ] 所有界面遵循闲鱼设计规范（xianyuTheme）
- [ ] 代码通过 TypeScript 类型检查
- [ ] 无明显性能问题（列表滚动流畅、输入无延迟）

## 依赖

- 后端API已在 `backend/api/routes/message.py` 实现
- 后端配置API已在 `backend/api/routes/config.py` 实现
- 现有前端代码在 `xianyu-ai-app/src/` 目录

## 关键文件

### 现有文件
- `xianyu-ai-app/src/screens/Message/MessageListScreen.tsx` - 消息列表
- `xianyu-ai-app/src/screens/Message/MessageDetailScreen.tsx` - 消息详情
- `xianyu-ai-app/src/screens/Settings/AIConfigScreen.tsx` - AI配置
- `xianyu-ai-app/src/api/message.ts` - 消息API
- `xianyu-ai-app/src/store/messageSlice.ts` - Redux状态
- `xianyu-ai-app/src/lib/liveEvents.ts` - 实时事件

### 后端API
- `backend/api/routes/message.py` - 消息路由（/conversations, /send, /auto-reply等）
- `backend/api/routes/config.py` - 配置路由

## 任务分解

### 1. 评估现有实现
- [x] 检查现有消息列表和详情页代码
- [ ] 识别需要改进的地方
- [ ] 确认与后端API的集成情况

### 2. 实现改进
- [ ] 优化消息列表的交互体验
- [ ] 优化消息详情页的发送流程
- [ ] 增强AI配置界面的可用性

### 3. 集成测试
- [ ] 手动测试所有消息相关功能
- [ ] 确保与WebSocket实时同步正常工作

## 注意事项

- 遵循项目现有的代码风格和设计规范
- 复用现有组件（React Native Paper）
- 确保与Redux状态管理的正确集成
- 注意处理网络错误和边界情况
