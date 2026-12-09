import json
import re
import urllib.request

env = open("/etc/agent/loop.env", encoding="utf-8").read()
token = re.search(r"^CUA_LOOP_TOKEN=(.*)$", env, re.M).group(1).strip()
body = json.dumps({"model": "cua-system1",
                   "messages": [{"role": "user", "content": "how many documents"}]}).encode()
request = urllib.request.Request(
    "http://127.0.0.1:8766/v1/chat/completions", data=body, method="POST",
    headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
with urllib.request.urlopen(request, timeout=20) as reply:
    data = json.loads(reply.read().decode())
print(json.dumps(data.get("cua", {}), indent=1))
print(json.dumps(data.get("choices", [{}])[0].get("message", {}), indent=1))
