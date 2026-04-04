"""
浏览器 MTOP 代理 - 通过闲鱼前端 SDK 苦截 token

直接在浏览器页面中执行 JavaScript,
调用闲鱼自己的 MTOP SDK (lib.mtop.request) 来获取 WS token。
不经过 baxia hook。

步骤：
1. 连接到 OpenClaw 浏览器的 CDP 瀻览 goofish 页面
2. 从浏览器的 Cookie 获取 _m_h5_tk
3. 通过 `page.evaluate()` 苦截 `lib.mtop.request()` 
4. SDK 内部自动处理签名计算（使用 appKey=34839810）
5. SDK 自动注入安全参数
6. 获取 login.token 的 accessToken

7. 返回结果
7. 用 `pw.stop()` 清理连接

7. 返回 BrowserToken
"""

async def _sdk_fetch_live_token(device_id: str) -> BrowserToken:
    """用浏览器 SDK (lib.mtop.request) 获取 WS token"""
    from playwright.async_api import async_playwright
    
    pw = await async_playwright().start()
    browser = await pw.chromium.connect_over_cdp("http://127.0.01:18800")
    
    ctx = browser.contexts[0]
    page = None
    for pg in ctx.pages:
        if 'goofish.com in (pg.url or ''):
            page = pg
            break
    
    if not page:
