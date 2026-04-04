"""
Direct MTOP test - skip has_login, use full cookie directly
"""
import asyncio
import sys
import os
import hashlib
import time
import json

os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import aiohttp
from yarl import URL

# Full cookie from Playwright CDP extraction
with open(os.path.join(os.path.dirname(__file__), "full_cookie.txt"), "r") as f:
    RAW_COOKIE = f.read().strip()

GOOFISH_ORIGIN = "https://www.goofish.com"
GOOFISH_MTOP_BASE = "https://h5api.m.goofish.com"
MTOP_APP_KEY = "34839810"


async def main():
    print("=" * 60)
    print("Direct MTOP Test (no has_login)")
    print("=" * 60)

    # Parse cookies
    cookie_map = {}
    for chunk in RAW_COOKIE.split(";"):
        chunk = chunk.strip()
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        cookie_map[key.strip()] = value.strip()

    print(f"Cookie keys: {sorted(cookie_map.keys())}")
    print(f"Has cookie2: {'cookie2' in cookie_map}")
    print(f"Has sgcookie: {'sgcookie' in cookie_map}")
    print(f"Has x5sec: {'x5sec' in cookie_map}")
    
    # Get _m_h5_tk
    tk_full = cookie_map.get("_m_h5_tk", "")
    tk = tk_full.split("_")[0] if "_" in tk_full else tk_full
    print(f"_m_h5_tk token: {tk}")

    jar = aiohttp.CookieJar(unsafe=True)
    # Set cookies for both domains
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

        # Check what cookies will be sent
        cookies_for_mtop = session.cookie_jar.filter_cookies(URL(GOOFISH_MTOP_BASE))
        cookie_header = "; ".join(f"{k}={v.value}" for k, v in cookies_for_mtop.items())
        print(f"\nCookie header length for h5api: {len(cookie_header)} chars")
        print(f"Cookie keys for h5api: {sorted(cookies_for_mtop.keys())}")

        api = "mtop.taobao.idlemessage.pc.loginuser.get"
        v = "1.0"
        data_str = "{}"

        # Step 1: Bootstrap GET (no sign needed)
        print("\n[1] Bootstrap GET (no sign)...")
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
            print(f"  Status: {resp.status}")
            print(f"  Response: {text[:300]}")
            
            # Check for Set-Cookie
            for val in resp.headers.getall('Set-Cookie', []):
                if '_m_h5_tk' in val:
                    print(f"  Set-Cookie _m_h5_tk: {val.split(';')[0]}")

        # Step 2: MTOP call with sign
        print("\n[2] MTOP call with MD5 sign...")
        # Re-read token (might have been refreshed)
        cookies_for_mtop = session.cookie_jar.filter_cookies(URL(GOOFISH_MTOP_BASE))
        tk_cookie = cookies_for_mtop.get("_m_h5_tk")
        tk = tk_cookie.value.split("_")[0] if tk_cookie else cookie_map.get("_m_h5_tk", "").split("_")[0]
        print(f"  Token: {tk}")

        t = str(int(time.time() * 1000))
        sign = hashlib.md5(f"{tk}&{t}&{MTOP_APP_KEY}&{data_str}".encode()).hexdigest()
        print(f"  Sign: {sign}")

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
            print(f"  Status: {resp.status}")
            print(f"  Response: {text[:500]}")

        # Step 3: Try with requests (synchronous) for comparison
        print("\n[3] Try with requests library...")
        import requests
        
        req_session = requests.Session()
        for key, value in cookie_map.items():
            req_session.cookies.set(key, value, domain='.goofish.com')
        
        tk_r = cookie_map.get("_m_h5_tk", "").split("_")[0]
        t_r = str(int(time.time() * 1000))
        sign_r = hashlib.md5(f"{tk_r}&{t_r}&{MTOP_APP_KEY}&{data_str}".encode()).hexdigest()
        
        resp = req_session.post(
            f"{GOOFISH_MTOP_BASE}/h5/{api}/{v}/",
            data={
                "jsv": "2.7.2",
                "appKey": MTOP_APP_KEY,
                "t": t_r,
                "sign": sign_r,
                "api": api,
                "v": v,
                "type": "originaljson",
                "dataType": "json",
                "timeout": "20000",
                "needLogin": "true",
                "sessionOption": "AutoLoginOnly",
                "ecode": "0",
                "data": data_str,
            },
            headers={
                "Origin": GOOFISH_ORIGIN,
                "Referer": "https://www.goofish.com/im",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        print(f"  Status: {resp.status_code}")
        print(f"  Response: {resp.text[:500]}")


if __name__ == "__main__":
    asyncio.run(main())
