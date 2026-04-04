import urllib.request
import json
import re

url = 'http://localhost:13000'

# Get the main page to understand the API structure
try:
    req = urllib.request.Request(url)
    resp = urllib.request.urlopen(req, timeout=5)
    html_content = resp.read().decode('utf-8')
    
    # Look for API endpoints in the HTML
    api_pattern = r'/api/[\w/]+'
    api_endpoints = re.findall(api_pattern, html_content)
    
    print("Found API endpoints in HTML:")
    for endpoint in set(api_endpoints):
        print(f"  {endpoint}")
    
    # Try to find events-related endpoints
    events_pattern = r'[\w/]*(?i)events[\w/]*'
    matches = re.search(events_pattern, html_content)
    if matches:
        print(f"\nFound events reference: {matches.group()}")
        
except Exception as e:
    print(f"Error: {e}")