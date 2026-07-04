import urllib.request
import json

data = json.dumps({
    "email": "level3@corporate.com",
    "password": "securepassword",
    "full_name": "John Doe"
}).encode('utf-8')

req = urllib.request.Request("http://localhost:8000/api/v1/auth/signup", data=data, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req) as response:
        print("Success:", response.read().decode())
except urllib.error.HTTPError as e:
    print("Error:", e.read().decode())
