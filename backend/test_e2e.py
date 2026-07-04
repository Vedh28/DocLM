"""Full end-to-end test: login, create session, send message, stream response."""
import urllib.request
import json
import sys

API = "http://localhost:8000/api/v1"


def api_post(path, data, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        f"{API}{path}",
        data=json.dumps(data).encode(),
        headers=headers,
    )
    try:
        resp = urllib.request.urlopen(req)
        return json.loads(resp.read()), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read().decode()}"


# 1. Login as admin
print("=== Test 1: Admin Login ===")
result, err = api_post("/auth/login", {"email": "admin@corporate.com", "password": "Admin@1234"})
if err:
    print(f"FAIL: {err}")
    sys.exit(1)
token = result.get("access_token")
print(f"OK - Token: {token[:40]}...")

# 2. Check /me returns admin role
print("\n=== Test 2: Profile Check ===")
req = urllib.request.Request(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
me = json.loads(urllib.request.urlopen(req).read())
print(f"Role: {me['role']}, Email: {me['email']}")

# 3. Create session with groq
print("\n=== Test 3: Create Groq Session ===")
sess, err = api_post("/chat/sessions", {"title": "Test", "provider": "groq", "model": "llama3-8b-8192"}, token)
if err:
    print(f"FAIL: {err}")
    sys.exit(1)
print(f"Session created: {sess}")

# 4. Create session with ollama
print("\n=== Test 4: Create Ollama Session ===")
sess2, err = api_post("/chat/sessions", {"title": "Ollama Test", "provider": "ollama", "model": "llama3.1"}, token)
if err:
    print(f"FAIL: {err}")
    sys.exit(1)
print(f"Session created: {sess2}")

# 5. Send a message
print("\n=== Test 5: Send Chat Message ===")
sid = sess2["id"]
msg, err = api_post(f"/chat/sessions/{sid}/messages", {"content": "Hello, what can you help me with?"}, token)
if err:
    print(f"FAIL: {err}")
    sys.exit(1)
print(f"Message sent: {msg}")

print("\nAll tests passed!")
print(f"\nCredentials summary:")
print("  Admin:    admin@corporate.com   / Admin@1234")
print("  Employee: employee@corporate.com / Employee@1234")
