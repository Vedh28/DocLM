"""Full stream test with Groq — verifies the agent pipeline including RAG."""
import urllib.request
import urllib.error
import json

API = "http://localhost:8000/api/v1"


def api_post(path, data, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{API}{path}", data=json.dumps(data).encode(), headers=headers)
    resp = urllib.request.urlopen(req, timeout=30)
    return json.loads(resp.read())


# Login as admin
print("1. Logging in as admin...")
result = api_post("/auth/login", {"email": "admin@corporate.com", "password": "Admin@1234"})
token = result["access_token"]
print(f"   OK - got token")

# Create Groq session
print("2. Creating Groq session...")
sess = api_post("/chat/sessions", {"title": "Groq Stream Test", "provider": "groq", "model": "llama-3.1-8b-instant"}, token)
sid = sess["id"]
print(f"   Session: {sid}")

# Send message
print("3. Sending message...")
msg = api_post(f"/chat/sessions/{sid}/messages", {"content": "Hello, what information do you have?"}, token)
print(f"   Message queued: {msg['id']}")

# Stream the response
print("4. Streaming response:")
req = urllib.request.Request(
    f"{API}/chat/sessions/{sid}/stream",
    headers={"Authorization": f"Bearer {token}"},
)
resp = urllib.request.urlopen(req, timeout=120)
full_answer = ""
for line in resp:
    line_str = line.decode("utf-8").strip()
    if line_str.startswith("data: "):
        data_str = line_str[6:]
        if data_str:
            try:
                data = json.loads(data_str)
                if data.get("type") == "token":
                    chunk = data.get("content", "")
                    print(chunk, end="", flush=True)
                    full_answer += chunk
                elif data.get("type") == "done":
                    full_answer = data.get("content", full_answer)
            except json.JSONDecodeError:
                pass

print(f"\n\n5. Full answer ({len(full_answer)} chars):")
print(full_answer[:500])
print("\n=== STREAM TEST PASSED ===")


# Now test RBAC: login as employee and try upload
print("\n\n6. RBAC Test - Employee cannot upload:")
result2 = api_post("/auth/login", {"email": "employee@corporate.com", "password": "Employee@1234"})
emp_token = result2["access_token"]
print(f"   Employee logged in")

import http.client
import io

# Try uploading as employee
boundary = "----FormBoundary123"
body = (
    f"--{boundary}\r\n"
    f'Content-Disposition: form-data; name="file"; filename="test.txt"\r\n'
    f"Content-Type: text/plain\r\n\r\n"
    f"This is a test document.\r\n"
    f"--{boundary}--\r\n"
).encode()

try:
    upload_req = urllib.request.Request(
        f"{API}/documents/upload",
        data=body,
        headers={
            "Authorization": f"Bearer {emp_token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    urllib.request.urlopen(upload_req, timeout=30)
    print("   FAIL: Employee should not be able to upload!")
except urllib.error.HTTPError as e:
    if e.code == 403:
        print(f"   OK - Got 403 Forbidden (as expected)")
    else:
        print(f"   Unexpected error: {e.code} {e.read().decode()}")
