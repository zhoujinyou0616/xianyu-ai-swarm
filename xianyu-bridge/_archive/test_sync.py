import requests, hashlib, json, time, sys

cookie = '_m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; _m_h5_tk_enc=4a571e74df5d09f1ac1f4c63505b8ae3; t=f26926ae68a970f3226dde779b57467c; _tb_token_=f9ee33e883ad4; cna=+F5OInMRUk4CAd9oLEAwlcOe; unb=734100362'

session = requests.Session()
# Use exact same headers as XianyuAutoAgent
session.headers.update({
    'accept': 'application/json',
    'accept-language': 'zh-CN,zh;q=0.9',
    'cache-control': 'no-cache',
    'origin': 'https://www.goofish.com',
    'pragma': 'no-cache',
    'referer': 'https://www.goofish.com/',
    'sec-ch-ua': '"Not(A:Brand";v="99", "Google Chrome";v="136", "Chromium";v="136"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"',
    'sec-fetch-dest': 'empty',
    'sec-fetch-mode': 'cors',
    'sec-fetch-site': 'same-site',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
})

for pair in cookie.split('; '):
    k, v = pair.split('=', 1)
    session.cookies.set(k, v, domain='.goofish.com')

# hasLogin with full params (XianyuAutoAgent style)
cookies_dict = {c.name: c.value for c in session.cookies}
data = {
    'hid': cookies_dict.get('unb', ''),
    'ltl': 'true',
    'appName': 'xianyu',
    'appEntrance': 'web',
    '_csrf_token': '',
    'umidToken': '',
    'hsiz': '',
    'bizParams': 'taobaoBizLoginFrom=web',
    'mainPage': 'false',
    'isMobile': 'false',
    'lang': 'zh_CN',
    'returnUrl': '',
    'fromSite': '77',
    'isIframe': 'true',
    'documentReferer': 'https://www.goofish.com/',
    'defaultView': 'hasLogin',
    'umidTag': 'SERVER',
    'deviceId': cookies_dict.get('cna', ''),
}
resp = session.post('https://passport.goofish.com/newlogin/hasLogin.do', data=data)
login_ok = resp.json().get('content', {}).get('success', False)
print(f'1. has_login: {login_ok}')

# get token
appKey = '34839810'
device_id = 'test_device_001'
data_val = json.dumps({'appKey': '444e9908a51d1cb236a27862abc769c9', 'deviceId': device_id})
api = 'mtop.taobao.idlemessage.pc.login.token'
url = f'https://h5api.m.goofish.com/h5/{api}/1.0/'

# Get _m_h5_tk (may have been updated by hasLogin)
tk_val = session.cookies.get('_m_h5_tk', domain='.goofish.com')
tk = tk_val.split('_')[0] if tk_val else ''
print(f'2. _m_h5_tk token: {tk[:20]}...')

t = str(int(time.time() * 1000))
sign = hashlib.md5(f'{tk}&{t}&{appKey}&{data_val}'.encode()).hexdigest()

# POST with data in body (XianyuAutoAgent style)
resp = session.post(url, data={
    'jsv': '2.7.2',
    'appKey': appKey,
    't': t,
    'sign': sign,
    'api': api,
    'v': '1.0',
    'type': 'originaljson',
    'dataType': 'json',
    'timeout': '20000',
    'data': data_val,
})
print(f'3. token resp: {resp.text[:500]}')

try:
    j = resp.json()
    ret = j.get('ret', [])
    if any('SUCCESS' in r for r in ret):
        token = j.get('data', {}).get('accessToken', '')
        print(f'4. ACCESS TOKEN: {token[:60]}...')
        print('SUCCESS!')
    else:
        print(f'4. FAILED: {ret}')
except Exception as e:
    print(f'4. Error: {e}')
