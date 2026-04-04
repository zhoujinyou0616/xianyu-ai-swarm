import os

# Check environment variables
url = os.environ.get('XIANYU_BRIDGE_URL')
token = os.environ.get('XIANYU_BRIDGE_SECRET')

print(f"XIANYU_BRIDGE_URL: {url}")
print(f"XIANYU_BRIDGE_SECRET: {'***' if token else 'Not set'}")