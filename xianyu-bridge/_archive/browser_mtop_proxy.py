"""
浏览器 mtop 代理 — 通过 Playwright 绕过阿里系风控

当 Python aiohttp/requests 调用 mtop API 触发 RGV587_ERROR 风控时，
使用内嵌 Chromium 浏览器发起 fetch 请求（浏览器有 JS SDK 风控指纹，不会被拦截）。
"""

import asyncio
import json
import logging
from typing import Any

from playwright.async_api import async_playwright, Browser, BrowserContext, Page

logger = logging.getLogger(__name__)

# mtop fetch JS（含内联 MD5 实现，和浏览器 mtop.js 签名逻辑一致）
_MTOP_FETCH_JS = r"""
async (args) => {
    const { api, v, dataStr, appKey } = args;

    // Inline MD5 (RFC 1321)
    function md5(str) {
        const md5blk = s => { const r=[]; for(let i=0;i<64;i+=4) r[i>>2]=s.charCodeAt(i)+(s.charCodeAt(i+1)<<8)+(s.charCodeAt(i+2)<<16)+(s.charCodeAt(i+3)<<24); return r; };
        const add32 = (a,b) => (a+b)&0xFFFFFFFF;
        const cmn = (q,a,b,x,s,t) => { a=add32(add32(a,q),add32(x,t)); return add32((a<<s)|(a>>>(32-s)),b); };
        const ff=(a,b,c,d,x,s,t)=>cmn((b&c)|((~b)&d),a,b,x,s,t);
        const gg=(a,b,c,d,x,s,t)=>cmn((b&d)|(c&(~d)),a,b,x,s,t);
        const hh=(a,b,c,d,x,s,t)=>cmn(b^c^d,a,b,x,s,t);
        const ii=(a,b,c,d,x,s,t)=>cmn(c^(b|(~d)),a,b,x,s,t);
        const rhex=n=>{const h='0123456789abcdef'.split('');let s='';for(let j=0;j<4;j++)s+=h[(n>>(j*8+4))&0x0f]+h[(n>>(j*8))&0x0f];return s;};
        const hex=x=>x.map(rhex).join('');
        const md5cycle=(x,k)=>{let a=x[0],b=x[1],c=x[2],d=x[3];a=ff(a,b,c,d,k[0],7,-680876936);d=ff(d,a,b,c,k[1],12,-389564586);c=ff(c,d,a,b,k[2],17,606105819);b=ff(b,c,d,a,k[3],22,-1044525330);a=ff(a,b,c,d,k[4],7,-176418897);d=ff(d,a,b,c,k[5],12,1200080426);c=ff(c,d,a,b,k[6],17,-1473231341);b=ff(b,c,d,a,k[7],22,-45705983);a=ff(a,b,c,d,k[8],7,1770035416);d=ff(d,a,b,c,k[9],12,-1958414417);c=ff(c,d,a,b,k[10],17,-42063);b=ff(b,c,d,a,k[11],22,-1990404162);a=ff(a,b,c,d,k[12],7,1804603682);d=ff(d,a,b,c,k[13],12,-40341101);c=ff(c,d,a,b,k[14],17,-1502002290);b=ff(b,c,d,a,k[15],22,1236535329);a=gg(a,b,c,d,k[1],5,-165796510);d=gg(d,a,b,c,k[6],9,-1069501632);c=gg(c,d,a,b,k[11],14,643717713);b=gg(b,c,d,a,k[0],20,-373897302);a=gg(a,b,c,d,k[5],5,-701558691);d=gg(d,a,b,c,k[10],9,38016083);c=gg(c,d,a,b,k[15],14,-660478335);b=gg(b,c,d,a,k[4],20,-405537848);a=gg(a,b,c,d,k[9],5,568446438);d=gg(d,a,b,c,k[14],9,-1019803690);c=gg(c,d,a,b,k[3],14,-187363961);b=gg(b,c,d,a,k[8],20,1163531501);a=gg(a,b,c,d,k[13],5,-1444681467);d=gg(d,a,b,c,k[2],9,-51403784);c=gg(c,d,a,b,k[7],14,1735328473);b=gg(b,c,d,a,k[12],20,-1926607734);a=hh(a,b,c,d,k[5],4,-378558);d=hh(d,a,b,c,k[8],11,-2022574463);c=hh(c,d,a,b,k[11],16,1839030562);b=hh(b,c,d,a,k[14],23,-35309556);a=hh(a,b,c,d,k[1],4,-1530992060);d=hh(d,a,b,c,k[4],11,1272893353);c=hh(c,d,a,b,k[7],16,-155497632);b=hh(b,c,d,a,k[10],23,-1094730640);a=hh(a,b,c,d,k[13],4,681279174);d=hh(d,a,b,c,k[0],11,-358537222);c=hh(c,d,a,b,k[3],16,-722521979);b=hh(b,c,d,a,k[6],23,76029189);a=hh(a,b,c,d,k[9],4,-640364487);d=hh(d,a,b,c,k[12],11,-421815835);c=hh(c,d,a,b,k[15],16,530742520);b=hh(b,c,d,a,k[2],23,-995338651);a=ii(a,b,c,d,k[0],6,-198630844);d=ii(d,a,b,c,k[7],10,1126891415);c=ii(c,d,a,b,k[14],15,-1416354905);b=ii(b,c,d,a,k[5],21,-57434055);a=ii(a,b,c,d,k[12],6,1700485571);d=ii(d,a,b,c,k[3],10,-1894986606);c=ii(c,d,a,b,k[10],15,-1051523);b=ii(b,c,d,a,k[1],21,-2054922799);a=ii(a,b,c,d,k[8],6,1873313359);d=ii(d,a,b,c,k[15],10,-30611744);c=ii(c,d,a,b,k[6],15,-1560198380);b=ii(b,c,d,a,k[13],21,1309151649);a=ii(a,b,c,d,k[4],6,-145523070);d=ii(d,a,b,c,k[11],10,-1120210379);c=ii(c,d,a,b,k[2],15,718787259);b=ii(b,c,d,a,k[9],21,-343485551);x[0]=add32(a,x[0]);x[1]=add32(b,x[1]);x[2]=add32(c,x[2]);x[3]=add32(d,x[3]);};
        let n=str.length,state=[1732584193,-271733879,-1732584194,271733878],i;
        for(i=64;i<=n;i+=64)md5cycle(state,md5blk(str.substring(i-64,i)));
        str=str.substring(i-64);const tail=[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0];
        for(i=0;i<str.length;i++)tail[i>>2]|=str.charCodeAt(i)<<((i%4)<<3);
        tail[i>>2]|=0x80<<((i%4)<<3);
        if(i>55){md5cycle(state,tail);for(i=0;i<16;i++)tail[i]=0;}
        tail[14]=n*8;md5cycle(state,tail);return hex(state);
    }

    const cookies = document.cookie;
    const tkMatch = cookies.match(/_m_h5_tk=([^;]+)/);
    if (!tkMatch) return {error: 'no _m_h5_tk cookie'};
    const tk = tkMatch[1].split('_')[0];
    const t = Date.now().toString();
    const sign = md5(`${tk}&${t}&${appKey}&${dataStr}`);

    const url = `https://h5api.m.goofish.com/h5/${api}/${v}/?jsv=2.7.2&appKey=${appKey}&t=${t}&sign=${sign}&api=${api}&v=${v}&type=originaljson&accountSite=xianyu&dataType=json&timeout=20000&sessionOption=AutoLoginOnly`;

    const resp = await fetch(url, {
        method: 'POST',
        headers: {'Content-Type': 'application/x-www-form-urlencoded'},
        body: `data=${encodeURIComponent(dataStr)}`,
        credentials: 'include'
    });
    return await resp.json();
}
"""


class BrowserMtopProxy:
    """通过 Playwright 浏览器代理 mtop API 调用，绕过阿里系风控"""

    def __init__(self, cookie_str: str, headless: bool = True):
        self.cookie_str = cookie_str
        self.headless = headless
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        """启动浏览器并注入 Cookie"""
        if self._page:
            return

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=['--disable-blink-features=AutomationControlled'],
        )
        self._context = await self._browser.new_context(
            user_agent=(
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/136.0.0.0 Safari/537.36'
            ),
        )

        # Inject cookies
        cookies = []
        for pair in self.cookie_str.split('; '):
            if '=' not in pair:
                continue
            k, v = pair.split('=', 1)
            cookies.append({
                'name': k.strip(),
                'value': v.strip(),
                'domain': '.goofish.com',
                'path': '/',
            })
        await self._context.add_cookies(cookies)

        # Navigate to trigger mtop JS SDK initialization
        self._page = await self._context.new_page()
        await self._page.goto(
            'https://www.goofish.com/',
            wait_until='domcontentloaded',
        )
        await asyncio.sleep(3)

        # Verify cookie loaded
        doc_cookie = await self._page.evaluate('document.cookie')
        if '_m_h5_tk' not in doc_cookie:
            logger.warning("BrowserMtopProxy: _m_h5_tk not found after page load")

        logger.info("BrowserMtopProxy: browser ready")

    async def call_mtop(
        self,
        api: str,
        data: dict[str, Any] | None = None,
        v: str = "1.0",
        app_key: str = "34839810",
    ) -> dict[str, Any]:
        """
        通过浏览器调用 mtop API

        Args:
            api: mtop API 名称
            data: 请求数据
            v: API 版本
            app_key: 应用 key

        Returns:
            dict: API 响应
        """
        if not self._page:
            await self.start()

        data_str = json.dumps(data or {}, separators=(',', ':'))
        async with self._lock:
            result = await self._page.evaluate(
                _MTOP_FETCH_JS,
                {'api': api, 'v': v, 'dataStr': data_str, 'appKey': app_key},
            )
        return result

    async def fetch_live_token(self, device_id: str) -> tuple[str, str]:
        """
        获取 WS 实时通道 token

        Args:
            device_id: 设备 ID

        Returns:
            (access_token, refresh_token)
        """
        result = await self.call_mtop(
            "mtop.taobao.idlemessage.pc.login.token",
            data={
                "appKey": "444e9908a51d1cb236a27862abc769c9",
                "deviceId": device_id,
            },
        )

        ret = result.get("ret", [])
        if not any("SUCCESS" in r for r in ret):
            raise RuntimeError(f"Token fetch failed: {ret}")

        token_data = result.get("data", {})
        access_token = token_data.get("accessToken", "")
        if not access_token:
            raise RuntimeError(f"No accessToken in response: {result}")

        refresh_token = token_data.get("refreshToken", "")
        expires_ms = token_data.get("accessTokenExpiredTime", "0")
        logger.info(
            f"BrowserMtopProxy: got live token "
            f"(expires in {expires_ms}ms)"
        )
        return access_token, refresh_token

    async def get_cookie_string(self) -> str:
        """获取当前浏览器 Cookie 字符串"""
        if not self._page:
            return self.cookie_str
        return await self._page.evaluate('document.cookie')

    async def close(self) -> None:
        """关闭浏览器"""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        self._page = None
        self._context = None
        self._browser = None
        self._playwright = None
        logger.info("BrowserMtopProxy: browser closed")

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *_):
        await self.close()
