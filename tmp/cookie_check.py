import urllib.request, os, json
from datetime import datetime

url = os.environ.get('XIANYU_BRIDGE_URL', 'http://localhost:13000')
token = os.environ.get('XIANYU_BRIDGE_SECRET', 'change-me')

req = urllib.request.Request(url + '/api/accounts')
req.add_header('Authorization', 'Bearer ' + token)

try:
    resp = urllib.request.urlopen(req, timeout=10)
    data = json.loads(resp.read())
except Exception as e:
    print(f'Bridge API 请求失败: {e}')
    exit(1)

accounts = data if isinstance(data, list) else data.get('items', data)
warnings = []

for a in accounts:
    name = a.get('nickname') or a.get('xianyu_id', '未知')
    cookie_exp = a.get('cookie_expires_at')
    status = a.get('status')

    if cookie_exp:
        dt = datetime.fromisoformat(cookie_exp.replace('Z', '+00:00'))
        days_left = (dt - datetime.now(dt.tzinfo)).days
        if days_left < 3:
            warnings.append(f'{name} Cookie 将在 {days_left} 天后过期')

    if status in ['expired', 'error']:
        warnings.append(f'{name} 状态异常: {status}')

if warnings:
    print('Cookie 预警: ' + '; '.join(warnings))
else:
    print('所有 Cookie 状态正常')
