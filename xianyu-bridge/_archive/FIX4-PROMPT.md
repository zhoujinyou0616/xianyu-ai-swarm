Integrate the XianyuAutoAgent protocol into xianyu-bridge-v2.

The XianyuAutoAgent project at D:\gitwork\XianyuAutoAgent\ has a WORKING闲鱼 WS protocol that uses ONLY web browser cookies (no cookie2/sgcookie needed).

Your task: Replace the current ws_connection.py and mtop_client.py with a new implementation based on XianyuAutoAgent's approach.

Source files to study:
- D:\gitwork\XianyuAutoAgent\main.py (778 lines - WS connection, heartbeat, message handling)
- D:\gitwork\XianyuAutoAgent\XianyuApis.py (300 lines - mtop API, token, login)
- D:\gitwork\XianyuAutoAgent\utils\xianyu_utils.py (sign generation, msgpack decoder)

Key implementation details from XianyuAutoAgent:

1. Cookie: Just web browser cookies from goofish.com (unb, _m_h5_tk, _m_h5_tk_enc, t, _tb_token_, cna)
2. Login check: POST https://passport.goofish.com/newlogin/hasLogin.do
3. Token: POST mtop.taobao.idlemessage.pc.login.token with appKey=34839810
4. Sign: MD5(token&t&appKey&data) where appKey=34839810
5. WS URL: wss://wss-goofish.dingtalk.com/
6. WS headers: Cookie + standard browser headers (Origin: https://www.goofish.com)
7. WS init: subscribe with token, then syncMsg
8. Heartbeat: every 15s
9. Token refresh: every 3600s, reconnect WS after refresh
10. Message format: JSON with code/command/headers/data fields
11. Message decrypt: base64 → msgpack decode (xianyu_utils.py has full implementation)

Steps:
1. Copy xianyu_utils.py to xianyu_bridge/utils.py (keep trans_cookies, generate_sign, generate_device_id, generate_mid, decrypt)
2. Rewrite ws_connection.py based on XianyuAutoAgent's main.py XianyuLive class:
   - __init__: cookies_str, session with cookies
  - hasLogin() → POST hasLogin.do, auto-refresh cookies
  - get_token(device_id) → POST mtop API with sign, return accessToken
  - clear_duplicate_cookies() → clean cookie jar
  - get_item_info(item_id) → fetch product details

- ws_connection.py:
  - Copy the WS connect/heartbeat/init/message handling from main.py
  - XianyuLive class: connect WS, init with token, heartbeat loop, message parsing
  - Use websockets library (add to requirements.txt if needed)
  - Parse incoming messages: base64 decode → msgpack decode → extract chat content
  - Send messages: base64 encode JSON payload

Keep the existing interface (AccountSlot uses ws_connection and mtop_client).
Update account_manager.py if needed to match new init signatures.
Update requirements.txt to add 'websockets' package.

After implementation:
1. Run: D:\gitwork\xianyu-bridge-v2\venv\Scripts\python.exe -c "from xianyu_bridge.ws_connection import XianyuWSConnection; from xianyu_bridge.mtop_client import XianyuApis; print('OK')"
2. Run the bridge: D:\gitwork\xianyu-bridge-v2\venv\Scripts\python.exe -m xianyu_bridge.main
3. Test health: check http://localhost:13000/health

Commit when done.
