# 咸鱼 AI 客服 Windows 一键安装说明

## 1. 适用对象

这份文档给最终客户和现场实施人员使用，目标是：

- 不用命令行
- 不需要手工安装 Python
- 不依赖开发机的 `D:\gitwork` 路径
- 安装后自动注册为 Windows 服务
- 机器重启后仍可继续运行

## 2. 安装包位置

当前可交付的 Windows 一键安装包：

- 安装器：[XianyuAICustomerService-Installer.exe](D:/gitwork/xianyu-ai-customer-service/artifacts/windows-service/XianyuAICustomerService-Installer.exe)
- 备用压缩包：[XianyuAICustomerService-Package.zip](D:/gitwork/xianyu-ai-customer-service/artifacts/windows-service/XianyuAICustomerService-Package.zip)

## 3. 这版安装器已经自动处理的事情

安装器会自动完成以下动作：

- 自动选择安装目录，不依赖开发机路径
- 自动复制后端程序和运行依赖
- 自动生成 `.env`
- 自动生成 `Bridge Secret`
- 自动生成 `Cookie` 加密密钥
- 自动创建 `data/` 和 `logs/` 目录
- 自动注册 Windows 服务
- 自动启动服务

这意味着客户机器上不需要再单独安装：

- Python
- pip
- 虚拟环境
- 启动脚本

## 4. 默认安装位置

默认安装到：

```text
C:\Program Files\XianyuAICustomerService
```

说明：

- 这个路径是安装器自动决定的，不会使用开发机上的 `D:\gitwork`
- 如果后续需要定制安装目录，可以在技术支持场景下通过安装参数覆盖

## 5. 安装步骤

### 步骤 1

把安装器拷贝到客户电脑，例如桌面。

### 步骤 2

右键 `XianyuAICustomerService-Installer.exe`，选择：

```text
以管理员身份运行
```

### 步骤 3

等待安装器自动完成以下动作：

- 复制程序
- 写入配置
- 注册服务
- 启动服务

### 步骤 4

安装成功后，浏览器打开：

- 管理后台：[http://127.0.0.1:13000/](http://127.0.0.1:13000/)
- 接口文档：[http://127.0.0.1:13000/docs](http://127.0.0.1:13000/docs)

## 6. 安装后首次配置

安装成功不代表已经能自动回复，还需要完成这几步：

### 6.1 登录闲鱼账号

进入后台后，在账号页面扫码登录闲鱼。

目标结果：

- 账号显示 `connected=true`

### 6.2 配置 AI 模型

进入 `AI 设置`：

1. 选择模型厂商
2. 选择模型
3. 输入 Key
4. 点击校验
5. 校验通过后保存

### 6.3 检查砍价策略

进入 `AI 设置 -> 砍价策略`，确认：

- 默认客户折扣
- 新客折扣
- VIP 折扣
- 最少接受轮次

### 6.4 如需装手机 APP

安装这个 APK：

- [xianyu-companion-debug.apk](D:/gitwork/xianyu-ai-customer-service/artifacts/xianyu-companion-debug.apk)

然后在后台生成二维码，用手机 APP 扫码绑定。

## 7. 如何确认安装成功

满足以下 5 条，说明安装成功：

1. 能打开 [http://127.0.0.1:13000/](http://127.0.0.1:13000/)
2. 能打开 [http://127.0.0.1:13000/health](http://127.0.0.1:13000/health)
3. Windows 服务列表中存在“咸鱼 AI 客服服务”
4. 安装目录下存在 `app\logs\`
5. 安装目录下存在 `app\.env`

## 8. 服务运行方式

这套不是“打开一个窗口挂着跑”，而是：

- 注册为 Windows 服务
- 后台常驻运行
- 可随系统长期运行

所以客户日常不需要再手动敲命令启动。

## 9. 升级方式

如果后续给客户发新版本：

1. 重新运行新的安装器
2. 安装器会覆盖程序文件
3. 保留已有 `.env`
4. 重新启动服务

这意味着客户已有配置不会因为升级被清空。

## 10. 卸载方式

安装目录里会保留卸载脚本：

- `uninstall-service.cmd`

使用方式：

1. 右键
2. 以管理员身份运行

## 11. 常见问题

### 11.1 后台打不开

检查：

- 安装器是否以管理员身份运行
- 服务是否安装成功
- `13000` 端口是否被占用

### 11.2 模型校验失败

常见原因：

- Key 错误
- 账户余额不足
- 模型名和厂商不匹配

### 11.3 账号在线但不自动回复

检查：

- 当前会话商品是否锁定
- 是否是自己卖的商品
- 当前窗口是否处于人工回复后的 5 分钟暂停期

### 11.4 APP 绑定失败

检查：

- 手机和电脑是否同一局域网
- APP 是否授予相机权限
- 是否使用了最新 APK

## 12. 对客户的推荐交付话术

可以直接这样说：

“这版是 Windows 一键安装包，不需要装 Python，也不需要用命令行。右键管理员运行后，会自动装成 Windows 服务，后台会一直运行。你只需要安装完后打开管理后台，登录闲鱼账号并配置模型，就可以开始使用。”
