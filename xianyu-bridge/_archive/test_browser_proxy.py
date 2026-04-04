"""Test BrowserMtopProxy"""
import asyncio
import sys
import io
import uuid
import logging
import traceback

import json

from xianyu_bridge.browser_mtop_proxy import BrowserMtopProxy

from playwright.async_api import async_playwright

from playwright.async_api import TimeoutError as PwTimeout

from playwright.async_api import Error as PwError

import warnings
warnings.filterwarnings('ignore')

COOKIE = (
    "_m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358"
    "; _m_h5_tk_enc=4a571e74df5d09f1ac1f4c63505b8ae3"
    "; t=f26926ae68a970f3226dde779b57467c"
    "; _tb_token_=f9ee33e883ad4"
    "; cna=+F5OInMRUk4CAd9oLEAwlcOe"
    "; unb=734100362"
)

# logging.basicConfig(level=logging.INFO)
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


async def main():
    proxy = BrowserMtopProxy(COOKIE, headless=True)
    try:
        print('1. Starting browser...', flush=True)
        await proxy.start()
        print('   Browser started', flush=True)

        print('2. Fetching live token...', flush=True)
        device_id = str(uuid.uuid4())
        access_token, refresh_token = await proxy.fetch_live_token(device_id)
        print(f'   access_token: {access_token[:50]}...', flush=True)
        print(f'   refresh_token: {refresh_token[:50]}...', flush=True)
        print('SUCCESS!', flush=True)
    except Exception as e:
        print(f'FAILED: {e}', flush=True)
        traceback.print_exc()
    finally:
        await proxy.close()


asyncio.run(main())
