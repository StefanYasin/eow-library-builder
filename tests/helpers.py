import json
import urllib.error
import urllib.request


def http_call(base, path, method="GET", token="test-token", headers=None, body=None):
    url = base + path
    hdrs = {"User-Agent": "eow-test"}
    if token:
        hdrs["X-EOW-Token"] = token
    data = None
    if method == "POST":
        hdrs["X-Requested-With"] = "EOW-UI"
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdrs["Content-Type"] = "application/json"
        else:
            data = b"{}"
    for k, v in (headers or {}).items():
        if v is None:
            hdrs.pop(k, None)
        else:
            hdrs[k] = v
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            raw = r.read()
            status = r.status
            rh = dict(r.headers)
    except urllib.error.HTTPError as e:
        raw = e.read()
        status = e.code
        rh = dict(e.headers)
    ctype = rh.get("Content-Type", "")
    if "application/json" in ctype:
        parsed = json.loads(raw.decode("utf-8")) if raw else None
    elif ctype.startswith("text/") or "application/pdf" in ctype:
        parsed = raw.decode("utf-8", "replace") if "text/" in ctype else raw
    else:
        parsed = raw
    return status, parsed, rh
