"""Black-box release smoke check using stdlib and real production embeddings."""
import json
import os
import re
import time
import urllib.error
import urllib.request

base = os.environ["DPDP_TEST_URL"]
password = os.environ["DPDP_TEST_PASSWORD"]
cookie = ""


def req(path, data=None, content_type="application/json"):
    headers = {"Origin": "https://test.invalid"}
    if data is not None:
        headers["Content-Type"] = content_type
    if cookie:
        headers["Cookie"] = cookie
    if isinstance(data, dict):
        data = json.dumps(data).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(base+path, data=data, headers=headers), timeout=180) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


for _ in range(90):
    try:
        if req("/api/health")[0] == 200:
            break
    except OSError:
        pass
    time.sleep(1)
else:
    raise AssertionError("Production container did not become ready.")
status, headers, body = req("/")
assert status == 200 and b"DPDP Policy Review" in body
assert "Content-Security-Policy" in headers
asset = re.search(rb'src="(/assets/[^"]+\.js)"', body).group(1).decode()
assert req(asset)[0] == 200
assert req("/dashboard")[0] == 200
assert req("/api/no-such-route")[0] == 404
assert req("/api/history/")[0] == 401
assert req("/api/auth/login", {"demo":True})[0] == 401
status, headers, _ = req("/api/auth/login", {"username":"release-check","password":password})
assert status == 200
set_cookie = headers["Set-Cookie"]
assert "HttpOnly" in set_cookie and "Secure" in set_cookie
cookie = set_cookie.split(";")[0]  # CI-only loopback HTTP; hosted browser sends Secure cookie over HTTPS.
assert req("/api/analyze-url", {"url":"https://example.org"})[0] == 403
boundary="release-test-1234"
body=(
    "--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; filename=\"synthetic.txt\"\r\n"
    "Content-Type: text/plain\r\n\r\n"
    "We collect email addresses to deliver account services. Users can withdraw consent easily. "
    "We protect personal data through encryption and access controls. We notify affected individuals and the Data Protection Board of breaches. "
    "Users may request correction or deletion. Contact our privacy representative to raise a complaint.\r\n--"+boundary+"--\r\n"
).encode()
status, _, result = req("/api/analyze-policy", body, "multipart/form-data; boundary="+boundary)
assert status == 200, (status, result[:250])
result=json.loads(result)
assert result["checklist_count"] == 16 and result["scored_count"] == 13
assert 0 <= result["overall_score"] <= 100
assert any(x["similarity_score"] > 35 for x in result["explanations"])
assert req("/api"+result["report_download_endpoint"])[2].startswith(b"%PDF")
assert req("/api/"+result["graph_path"])[1]["Content-Type"] == "image/png"
assert len(json.loads(req("/api/history/")[2])) == 1
assert req("/api/history/clear", {})[0] == 200
assert req("/api"+result["report_download_endpoint"])[0] == 404
assert req("/api/auth/logout", {})[0] == 200
assert req("/api/history/")[0] == 401
print("Production HTTP checks passed: SPA, password login, real MiniLM inference, report, deletion and session revocation.")
