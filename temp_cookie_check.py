import urllib.request
import os
import json
import sys

def check_xianyu_cookies():
    url = os.environ.get('XIANYU_BRIDGE_URL', 'http://localhost:13000')
    token = os.environ.get('XIANYU_BRIDGE_SECRET', 'change-me')
    
    try:
        req = urllib.request.Request(url + '/api/accounts')
        req.add_header('Authorization', 'Bearer ' + token)
        resp = urllib.request.urlopen(req, timeout=10)
        response_data = resp.read().decode('utf-8')
        print(f"Raw response: {response_data}")
        data = json.loads(response_data)
        
        accounts = data if isinstance(data, list) else data.get('items', data)
        print(f"Accounts data type: {type(data)}")
        print(f"Accounts: {accounts}")
        warnings = []
        
        for a in accounts:
            cookie_exp = a.get('cookie_expires_at')
            status = a.get('status')
            
            if cookie_exp:
                from datetime import datetime
                dt = datetime.fromisoformat(cookie_exp.replace('Z', '+00:00'))
                days_left = (dt - datetime.now()).days
                if days_left < 3:
                    warnings.append(f'{a.get("nickname", a.get("xianyu_id"))} Cookie 将在 {days_left} 天后过期')
            
            if status in ['expired', 'error']:
                warnings.append(f'{a.get("nickname", a.get("xianyu_id"))} 状态异常: {status}')
        
        if warnings:
            print('Cookie 预警: ' + '; '.join(warnings))
        else:
            print('所有 Cookie 状态正常')
            
    except Exception as e:
        print(f'检查失败: {str(e)}')
        return False
    
    return True

if __name__ == "__main__":
    check_xianyu_cookies()