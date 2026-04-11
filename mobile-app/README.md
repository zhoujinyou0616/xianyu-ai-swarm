# 咸鱼客服运营 APP

这个仓库是当前交付版本的 Android 运营 APP，用于和后台保持同一套消息、AI 回复配置和账号管理视图。

## 当前保留范围

- 消息模块
- 聊天详情页
- AI 回复配置页
- 账号与后台二维码绑定
- Android 构建配置

过时的设计说明和本地构建垃圾文件已经从仓库根目录移除。

## 主要功能

- 查看会话列表和聊天详情
- 以对话气泡方式展示消息
- 配置模型厂商、模型名称、接口地址和密钥
- 通过后台二维码快速绑定，不再手工录入 URL
- 查看账号在线状态和连接配置

## 构建要求

- Android Studio / Gradle
- Android SDK 34
- JDK 17

## 快速构建

```powershell
.\gradlew.bat assembleDebug
```

构建完成后，可将 APK 复制到交付工作区的 `artifacts/` 中统一发给客户。

仓库已经补齐 Gradle Wrapper，接手方不需要再先手工安装 Gradle。

## 关键目录

```text
mobile-app/
├── app/src/main/java/com/zeelin/xianyu/
│   ├── client/          # 后台接口客户端
│   ├── data/            # 本地数据层
│   ├── service/         # 安卓服务与监听
│   ├── ui/              # Compose UI
│   └── util/            # 工具类
├── app/src/main/res/    # 资源文件
├── ARCHITECTURE.md      # 技术结构说明
└── build.gradle.kts     # 根构建配置
```

## 交付要求

- 所有用户可见文案统一为中文
- 模型配置支持下拉选择和人工新增
- 扫描后台二维码时必须能直接唤起相机
- UI 风格与管理后台保持一致
