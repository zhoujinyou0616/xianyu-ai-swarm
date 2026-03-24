# 浏览器执行器方案

这套模式用于替代“服务器重放 Cookie”作为主接入路径：

- 手机端负责控制、查看状态、下发任务
- 商家电脑上的真实浏览器负责登录闲鱼和执行动作
- 后端负责配对、任务编排、日志和 AI 决策

## 当前已支持

- 手机端生成 6 位配对码
- 电脑端执行器用配对码绑定
- 执行器持续上报：
  - 当前页面 URL
  - 页面标题
  - 登录状态
  - 最近错误
- 手机端下发任务：
  - `open_goofish_im`
  - `check_login_state`
  - `capture_snapshot`
  - `navigate`

## 商家电脑启动方法

先安装 Python 依赖和 Playwright 浏览器：

```bash
source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

然后在手机端“浏览器执行器”页面生成配对码，并在商家电脑执行：

```bash
python services/browser_agent/runner.py \
  --api-base-url http://服务器地址:13000 \
  --pair-code ABC123
```

首次运行会保存本地状态，之后可以不再输入配对码：

```bash
python services/browser_agent/runner.py --api-base-url http://服务器地址:13000
```

## 当前定位

这是方案 1 的第一阶段：

- 已打通“手机端控制台 -> 浏览器执行器 -> 任务回传”
- 还没有在执行器里写入闲鱼 DOM 级消息同步和发送逻辑

下一步会继续补：

- 会话列表抓取
- 聊天详情抓取
- 输入框填充和人工确认发送
- 截图回传到手机端
