# 代码库探索与架构分析 - 任务计划

## 任务目标
全面探索闲鱼AI智能客服系统的代码库，理解其架构设计、核心组件和技术栈，为团队后续开发提供准确的知识基础。

## 探索步骤

### 阶段 1: 项目概览与文档分析
- [x] 读取 README.md 了解项目整体情况
- [x] 读取 CLAUDE.md 了解团队运营规则
- [x] 读取 API 文档了解接口设计
- [ ] 分析现有架构文档 (.plans/xianyu-ai/docs/architecture.md)
- [ ] 检查项目依赖 (requirements.txt, package.json)

### 阶段 2: 核心代码结构分析
- [ ] 分析后端 API 结构 (backend/api/main.py, routes/)
- [ ] 分析数据库模型 (database.py)
- [ ] 分析 Agent 系统架构 (agents/ 目录)
- [ ] 分析网关协议实现 (services/xianyu_gateway/)
- [ ] 分析消息总线机制 (message_bus.py)

### 阶段 3: 前端代码结构分析
- [ ] 分析商家端 App 结构 (xianyu-ai-app/)
- [ ] 分析 Web 管理端结构 (xianyu-web/)
- [ ] 理解前后端交互模式

### 阶段 4: 关键技术点深入
- [ ] AI 决策引擎实现 (agents/brain/decision_engine.py)
- [ ] 浏览器执行器协议 (docs/self-hosted/XIANYU_GATEWAY_PROTOCOL.md)
- [ ] WebSocket 通信机制 (backend/websocket/)
- [ ] Redis 配置和使用 (redis_config.py)

### 阶段 5: 架构总结与发现
- [ ] 绘制架构图（组件关系）
- [ ] 识别核心模块和依赖关系
- [ ] 记录关键技术决策
- [ ] 标注潜在问题和改进点

## 预期交付物
1. **架构分析报告** (findings.md)
   - 系统整体架构
   - 核心组件说明
   - 数据流和调用链
   - 技术栈总结

2. **关键发现**
   - [ARCHITECTURE] 架构设计亮点
   - [RESEARCH] 技术实现细节
   - [BUG] 潜在问题和风险点

3. **索引文件**
   - 所有重要文件的路径和行号引用
   - 模块间的依赖关系
   - 为后续开发提供导航

## 工作原则
- **2-Action Rule**: 每完成 2 次搜索/读取操作，立即更新 findings.md
- **只读原则**: 绝不修改任何项目代码（.plans/ 除外）
- **耐久性**: 用自然语言描述行为和契约，不仅记录路径
- **精确引用**: 所有发现必须包含文件路径和行号
