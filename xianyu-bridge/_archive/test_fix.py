"""
Fix test: 手动注入 cookie2 到 h5api 域
"""
import asyncio
import sys
import os
import json
import hashlib
import time

os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import aiohttp
from yarl import URL

RAW_COOKIE = "t=f26926ae68a970f3226dde779b57467c; cna=+F5OInMRUk4CAd9oLEAwlcOe; xlly_s=1; tracknick=y%E5%B0%8F%E6%9C%89; unb=734100362; mtop_partitioned_detect=1; havana_lgc_exp=1777277096208; _tb_token_=f9ee33e883ad4; csg=61b41419; sdkSilent=1774771943743; _m_h5_tk=df46eb8a9fa60ff300c572472fc886f7_1774694186102; _m_h5_tk_enc=c546b59e58d0b295ddc81cf7415f97bb"

GOOFISH_ORIGIN = "https://www.goofish.com"
GOOFISH_MTOP_BASE = "https://h5api.m.goofish.com"
MTOP_APP_KEY = "34839810"


async def main():
    print("=" * 60)
    print("Fix Test: inject cookie2 into h5api domain")
    print("=" * 60)

    cookie_map = {}
    for chunk in RAW_COOKIE.split(";"):
        if "=" not in chunk: continue
        key, value = chunk.split("=", 1)
        cookie_map[key.strip()] = value.strip()

    jar = aiohttp.CookieJar(unsafe=True)
    jar.update_cookies(cookie_map, response_url=URL(GOOFISH_ORIGIN))
    jar.update_cookies(cookie_map, response_url=URL(GOOFISH_MTOP_BASE))

    async with aiohttp.ClientSession(
        cookie_jar=jar,
        headers={
            "Origin": GOOFISH_ORIGIN,
            "Referer": "https://www.goofish.com/im",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        timeout=aiohttp.ClientTimeout(total=20),
    ) as session:

        # Step 1: has_login to get cookie2
        print("\n[1] has_login...")
        url = 'https://passport.goofish.com/newlogin/hasLogin.do'
        data = {'appName': 'xianyu', 'fromSite': '77'}
        async with session.post(url, params={'appName': 'xianyu', 'fromSite': '77'}, data=data) as resp:
            result = await resp.json()
            success = result.get('content', {}).get('success', False)
            print(f"  has_login: {success}")

            # Extract new cookies from Set-Cookie
            new_cookies = {}
            for val in resp.headers.getall('Set-Cookie', []):
                parts = val.split(';')[0]
                if '=' in parts:
                    k, v = parts.split('=', 1)
                    new_cookies[k.strip()] = v.strip()
            print(f"  New cookies from has_login: {list(new_cookies.keys())}")

        # Step 2: Inject cookie2 into h5api domain
        print("\n[2] Injecting new cookies into h5api.m.goofish.com domain...")
        for key in ('cookie2', 't', '_tb_token_', '_samesite_flag_'):
            if key in new_cookies:
                jar.update_cookies(
                    {key: new_cookies[key]},
                    response_url=URL(GOOFISH_MTOP_BASE)
                )
                print(f"  Injected: {key}={new_cookies[key][:20]}...")

        # Check what cookies would be sent to h5api
        cookies_for_mtop = session.cookie_jar.filter_cookies(URL(GOOFISH_MTOP_BASE))
        print(f"\n  Cookies for h5api.m.goofish.com:")
        for name, morsel in cookies_for_mtop.items():
            print(f"    {name}={morsel.value[:30]}...")

        # Step 3: Bootstrap token (to refresh _m_h5_tk)
        print("\n[3] Bootstrap MTOP token...")
        api = "mtop.taobao.idlemessage.pc.loginuser.get"
        v = "1.0"
        data_str = "{}"
        url = f"{GOOFISH_MTOP_BASE}/h5/{api}/{v}/"
        params = {
            "jsv": "2.7.2",
            "appKey": MTOP_APP_KEY,
            "api": api,
            "v": v,
            "type": "originaljson",
            "dataType": "json",
            "data": data_str,
        }
        async with session.get(url, params=params) as resp:
            text = await resp.text()
            print(f"  Response: {text[:300]}")

            # Check if new _m_h5_tk was set
            for val in resp.headers.getall('Set-Cookie', []):
                if '_m_h5_tk' in val:
                    parts = val.split(';')[0]
                    print(f"  New token: {parts}")

        # Step 4: MTOP call with fresh sign
        print("\n[4] MTOP API call...")
        cookies_for_mtop = session.cookie_jar.filter_cookies(URL(GOOFISH_MTOP_BASE))
        tk_cookie = cookies_for_mtop.get("_m_h5_tk")
        tk = tk_cookie.value.split("_")[0] if tk_cookie else ""
        print(f"  Token: {tk}")
        
        # Check cookie2 is present
        c2 = cookies_for_mtop.get("cookie2")
        print(f"  cookie2 present: {c2 is not None}, value: {c2.value[:20] if c2 else 'None'}...")

        t = str(int(time.time() * 1000))
        sign = hashlib.md5(f"{tk}&{t}&{MTOP_APP_KEY}&{data_str}".encode()).hexdigest()

        params = {
            "jsv": "2.7.2",
            "appKey": MTOP_APP_KEY,
            "t": t,
            "sign": sign,
            "api": api,
            "v": v,
            "type": "originaljson",
            "dataType": "json",
            "timeout": "20000",
            "needLogin": "true",
            "sessionOption": "AutoLoginOnly",
            "ecode": "0",
            "data": data_str,
        }
        async with session.post(url, data=params) as resp:
            text = await resp.text()
            print(f"  Response: {text[:500]}")


if __name__ == "__main__":
    asyncio.run(main())
