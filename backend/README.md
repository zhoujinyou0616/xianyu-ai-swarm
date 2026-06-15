# 咸鱼 AI 客服后端

这个仓库是当前交付版本的服务端主项目，负责闲鱼账号接入、消息同步、AI 自动回复、议价控制、管理后台和移动端配对接口。

## 当前保留范围

- `xianyu_bridge/`
  核心业务代码。
- `static/`
  管理后台前端。
- `tests/`
  回归测试和集成冒烟脚本。
- `.env.example`
  环境变量样板。
- `requirements.txt`
  Python 依赖清单。

历史归档、一次性调试脚本、验证截图和内部设计文档已经从仓库根目录移除。

## 运行要求

- Python 3.11+
- SQLite
- 可用的闲鱼登录态
- 可用的 LLM Key 和模型配置

## 快速启动

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
python -m xianyu_bridge.main
```

默认地址：

- 管理后台：`http://127.0.0.1:13000/`
- API 文档：`http://127.0.0.1:13000/docs`

## 关键目录

```text
backend/
├── static/              # 管理后台
├── tests/               # 回归测试
├── xianyu_bridge/       # 后端源码
├── .env.example         # 环境变量样板
├── requirements.txt     # 依赖清单
└── ecosystem.config.js  # 可选的进程托管配置
```

## 常用验证

```powershell
venv\Scripts\python.exe -m pytest tests
venv\Scripts\python.exe -m xianyu_bridge.main
```

## 跨网络访问

如果手机和电脑不在同一个局域网，移动端关联二维码里不能再使用 `192.168.x.x` 这类内网地址。

最省事的方案是直接使用 Tailscale：

- 在电脑和手机都安装并登录 Tailscale，加入同一个 Tailnet
- 后台会优先识别 `100.x.x.x` 这类 Tailscale 地址
- 在“移动端关联”页重新生成二维码即可跨网络访问

如果你已经有公网入口，也可以继续走公网模式：

推荐做法：

- 给这台电脑准备一个公网入口，例如域名 + 反向代理、Cloudflare Tunnel、frp，或者路由器端口映射。
- 在 `.env` 中设置 `XIANYU_BRIDGE_PUBLIC_BASE_URL=https://你的公网域名`
- 保证这个公网地址最终转发到当前后端监听端口，例如 `13000`
- 重启后端，再到管理后台的“移动端关联”页重新生成二维码

改造后，系统会：

- 在移动端关联页优先推荐 `XIANYU_BRIDGE_PUBLIC_BASE_URL`
- 检测到 Tailscale 时优先推荐 Tailnet 地址
- 生成二维码时优先把跨网络地址写进配对信息
- 没有配置公网地址时，明确提示“当前只适合局域网访问”

## Windows 服务打包

如需给 Windows 客户机交付免命令行版本，可执行：

```powershell
.\packaging\windows\build-windows-service-package.ps1
```

打包完成后会产出：

- `..\artifacts\windows-service\XianyuAICustomerService-Installer.exe`
- `..\artifacts\windows-service\XianyuAICustomerService-Package.zip`

## 运行期目录

- `data/`
  本地数据库目录，属于运行时数据，不作为源码清理目标。
- `logs/`
  运行日志目录，允许为空并按需自动生成。

## 交付要求

- 只在确认商品归属属于当前账号时自动回复
- 人工回复后单窗口暂停 AI 5 分钟
- 商品未锁定时不得自动成交或越权报价
- 所有改动必须先过测试，再交付客户使用
