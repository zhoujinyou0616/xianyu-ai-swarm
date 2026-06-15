# OpenZiti 跨网络连接 - 使用指南

## 架构概览

```
┌─────────────┐     OpenZiti 隧道      ┌──────────────────────┐
│  Android APP │ ◄──────────────────► │  腾讯云 Edge Router    │
│  (4G/5G网络) │    加密隧道传输        │  49.233.22.154:8442   │
└─────────────┘                        │                        │
                                       │  ┌─ Controller :8440  │
                                       │  └─ Edge Ctrl  :8441  │
                                       └──────────┬─────────────┘
                                                  │ OpenZiti 隧道
                                       ┌──────────▼─────────────┐
                                       │  Windows 后端 (你的电脑) │
                                       │  127.0.0.1:13090 监听   │
                                       └────────────────────────┘
```

## 服务器信息

| 项目 | 值 |
|---|---|
| 腾讯云 IP | `49.233.22.154` |
| SSH | `ubuntu@49.233.22.154` |
| 管理员密码 | `ZGogVSfhkMOxv84GwoZXXN9l_UR00HLL` |
| Controller | `https://49.233.22.154:8441` |
| Edge Router | `tls:49.233.22.154:8442` |
| Service | `xianyu-backend-service` |

## 本地后端配置

`.env` 中 OpenZiti 相关配置：

```env
XIANYU_OPENZITI_ENABLED=true
XIANYU_OPENZITI_SERVICE_NAME=xianyu-backend-service
XIANYU_OPENZITI_IDENTITY_PATH=./ziti-identity/host.json
XIANYU_OPENZITI_BIND_HOST=127.0.0.1
XIANYU_OPENZITI_BIND_PORT=13090
XIANYU_OPENZITI_INTERCEPT_SCHEME=http
XIANYU_OPENZITI_INTERCEPT_HOST=xianyu-bridge.ziti
XIANYU_OPENZITI_INTERCEPT_PORT=13000
XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH=./ziti-identity/mobile-enrollment.jwt
```

## 启动步骤

### 1. 启动后端

先停止已有的 Windows 服务（管理员终端）：
```powershell
net stop xianyu-ai-customer-service
```

然后启动（需要安装 openziti SDK）：
```bash
cd backend
pip install openziti
PYTHONUTF8=1 python -m xianyu_bridge.main
```

看到以下日志说明 OpenZiti 连接成功：
```
OpenZiti listener ready: 127.0.0.1:13090 -> service xianyu-backend-service
Starting OpenZiti hosted listener on 127.0.0.1:13090
Uvicorn running on http://0.0.0.0:13000
Uvicorn running on http://127.0.0.1:13090
```

### 2. 验证 OpenZiti 连接

在服务器上检查 terminator 是否注册：
```bash
ssh ubuntu@49.233.22.154
source ~/.ziti/quickstart/VM-0-14-ubuntu/VM-0-14-ubuntu.env
ziti edge login https://49.233.22.154:8441 -u admin -p $ZITI_PWD -y
ziti edge list terminators
```

正常输出应该显示 `xianyu-backend-service` 有一个 terminator。

### 3. 手机端配对

1. 浏览器打开管理面板 `http://你的电脑IP:13000`
2. 在管理面板生成配对二维码
3. 手机 APP 扫码，选择 **OpenZiti** 网络模式
4. APP 自动完成 enrollment 并保存 identity
5. 之后 APP 可通过 4G/5G 网络访问后端

## JWT 池管理

服务器上有 10 个预生成的移动端 JWT：

```bash
# SSH 到服务器
ssh ubuntu@49.233.22.154

# 查看 JWT 文件
ls ~/.ziti/quickstart/VM-0-14-ubuntu/xianyu-mobile-*.jwt

# 生成新的 JWT
source ~/.ziti/quickstart/VM-0-14-ubuntu/VM-0-14-ubuntu.env
ziti edge login https://49.233.22.154:8441 -u admin -p $ZITI_PWD -y
ziti edge create identity device xianyu-mobile-11 -o $ZITI_HOME/xianyu-mobile-11.jwt -a "xianyu-backend-dialers"
```

每个 JWT 只能用一次（配对后自动标记 `.used`）。将 JWT 文件下载后放到后端的 `ziti-identity/` 目录，更新 `.env` 中的 `XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH`。

## 服务器运维

### systemd 服务管理
```bash
sudo systemctl status ziti-controller   # 查看控制器状态
sudo systemctl restart ziti-controller  # 重启控制器
sudo systemctl status ziti-router       # 查看路由器状态
sudo systemctl restart ziti-router      # 重启路由器
```

### 日志位置
```bash
# 控制器日志
tail -f ~/.ziti/quickstart/VM-0-14-ubuntu/VM-0-14-ubuntu.log

# 路由器日志
journalctl -u ziti-router -f
```

### Ziti CLI 常用命令
```bash
source ~/.ziti/quickstart/VM-0-14-ubuntu/VM-0-14-ubuntu.env
ziti edge login https://49.233.22.154:8441 -u admin -p $ZITI_PWD -y

ziti edge list identities          # 查看所有身份
ziti edge list edge-routers        # 查看路由器状态
ziti edge list services            # 查看服务
ziti edge list terminators         # 查看终端连接
ziti edge list service-policies    # 查看策略
```

## 网络拓扑

```
端口用途：
  8440  Controller 管理面（路由器 ↔ 控制器）
  8441  Edge Controller（客户端认证/会话）
  8442  Edge Router（数据通道，手机通过此端口建立隧道）
  13000 后端 HTTP API（本地）
  13090 OpenZiti hosted listener（本地，SDK 监听）
```

## 注意事项

1. **腾讯云安全组**必须开放 8440、8441、8442 端口，否则手机无法连接
2. 本地后端启动时需要 `PYTHONUTF8=1` 环境变量（Windows 中文编码兼容）
3. 不要在后端目录创建名为 `openziti` 的文件夹（会与 Python 包冲突）
4. `openziti` Python SDK 版本为 1.6.0，`load()` 返回元组已在代码中处理
5. JWT 池文件是**一次性消费**的，每个 JWT 配对后会自动标记为 `.used`
