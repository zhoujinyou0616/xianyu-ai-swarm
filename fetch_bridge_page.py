import urllib.request

url = "http://localhost:13000/"

try:
    req = urllib.request.Request(url)
    resp = urllib.request.urlopen(req, timeout=10)
    content = resp.read().decode('utf-8')
    
    # Save to file for analysis
    with open('bridge_page.html', 'w', encoding='utf-8') as f:
        f.write(content)
    
    print("Saved bridge page to bridge_page.html")
    print("First 500 characters:")
    print(content[:500])
    
except Exception as e:
    print(f"Error fetching page: {e}")