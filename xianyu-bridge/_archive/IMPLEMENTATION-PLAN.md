# 闲鱼 WS 连接修复方案

## 问题
当前 bridge 的 WS 协议代码过于复杂（逆向工程产物），XianyuAutoAgent 项目已经验证了**网页版 Cookie 可以工作**，解决方案：直接从 XianyuAutoAgent 逽取核心协议代码，集成到 Bridge。

## 参考文件
- XianyuAutoAgent 源码: `D:\gitwork\XianyuAutoAgent\main.py`（778 行）
- `XianyuAutoAgent\XianyuApis.py`（300 行)
- `XianyuAutoAgent\XianyuAgent.py`（289 行)
- `D:\gitwork\XianyuAutoAgent\utils\xianyu_utils.py`（签名工具)

## 工作步骤
1. 复制 `XianyuAutoAgent\utils\xianyu_utils.py` 到 `xianyu_bridge/`
2. 复制 `XianyuAutoAgent\XianyuApis.py` 的 `XianyuApis` 类和核心方法
3. 重写 `ws_connection.py`，用 XianyuAutoAgent 的简化版本
4. 重写 `mtop_client.py` 适配新签名方式
5. 更新 `cookie_guard.py` 鏺接 `hasLogin` 刷新流程
6. 更新 `http_api.py` 添加 `/api/xianyu/ws/connect` 端点
7. 测试并提交

你要我现在开始执行吗？
