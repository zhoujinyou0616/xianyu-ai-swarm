"""
使用 Playwright 连接到已打开的浏览器，获取完整 Cookie（包括 httpOnly）
"""
import asyncio
import sys
import os
import json

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from playwright.async_api import async_playwright


async def main():
    print("Connecting to OpenClaw browser via CDP...")
    
    async with async_playwright() as p:
        # Connect to the OpenClaw browser's CDP endpoint
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:18800")
        
        # Get all contexts
        contexts = browser.contexts
        print(f"Found {len(contexts)} browser contexts")
        
        all_cookies = []
        for i, ctx in enumerate(contexts):
            cookies = await ctx.cookies()
            print(f"\nContext {i}: {len(cookies)} cookies")
            
            goofish_cookies = [c for c in cookies if 'goofish' in c.get('domain', '')]
            print(f"Goofish cookies: {len(goofish_cookies)}")
            
            for c in goofish_cookies:
                http_only = c.get('httpOnly', False)
                name = c.get('name', '?')
                value = c.get('value', '')[:40]
                domain = c.get('domain', '?')
                print(f"  {'[HTTPONLY]' if http_only else '          '} {name}={value}... domain={domain}")
            
            all_cookies.extend(goofish_cookies)
        
        # Build full cookie string
        cookie_str = "; ".join(f"{c['name']}={c['value']}" for c in all_cookies if 'goofish' in c.get('domain', ''))
        
        # Save to file
        output_path = os.path.join(os.path.dirname(__file__), "full_cookie.txt")
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(cookie_str)
        
        print(f"\nFull cookie saved to: {output_path}")
        print(f"Cookie length: {len(cookie_str)} chars")
        
        # Show which keys we have
        keys = set()
        for c in all_cookies:
            if 'goofish' in c.get('domain', ''):
                keys.add(c['name'])
        print(f"Cookie keys: {sorted(keys)}")
        print(f"Has cookie2: {'cookie2' in keys}")


if __name__ == "__main__":
    asyncio.run(main())
