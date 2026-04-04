import urllib.request
import json

url = "http://localhost:13000/api/events/pending"
token = "this-is-a-test-secret-key-for-dev-only-32chars-plus"

try:
    req = urllib.request.Request(url)
    req.add_header('Authorization', 'Bearer ' + token)
    req.add_header('Content-Type', 'application/json')
    resp = urllib.request.urlopen(req, timeout=10)
    data = json.loads(resp.read())
    
    events = data if isinstance(data, list) else data.get('items', [])
    
    print(f'Pending events: {len(events)}')
    
    if events:
        for i, e in enumerate(events[:5]):
            event_type = e.get('event_type', 'unknown')
            payload = e.get('payload', '')[:100]
            print(f'{i+1}. {event_type}: {payload}')
            
            # Provide recommendations based on event type
            if event_type == 'cookie_warning':
                print(f'   建议处理：检查并刷新Cookie配置')
            elif event_type == 'complex_message':
                print(f'   建议处理：人工回复复杂消息')
            elif event_type == 'account_error':
                print(f'   建议处理：检查账户连接状态')
            else:
                print(f'   建议处理：查看详情并手动处理')
    else:
        print("✅ 无待处理事件")
        
except urllib.error.HTTPError as e:
    if e.code == 401:
        print("❌ 认证失败 (401 Unauthorized) - 检查Token是否正确")
    else:
        print(f"❌ HTTP错误 {e.code}: {e.reason}")
except urllib.error.URLError as e:
    print(f"❌ 连接错误: {e.reason}")
except Exception as e:
    print(f"❌ 错误: {e}")