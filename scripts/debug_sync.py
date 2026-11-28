# ВРЕМЕННЫЙ скрипт: сертификаты адресов GitHub и проверка бесплатных JSON-хранилищ (CORS, запись/чтение)
import socket, ssl, json, urllib.request
def cert(host):
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=10) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                c = t.getpeercert(); i = dict(x[0] for x in c["issuer"])
                return f'{i.get("organizationName")} / {i.get("commonName")} | {t.cipher()[0]}'
    except Exception as e:
        return "ERR " + str(e)
for h in ["github.com", "api.github.com", "rinanight11666-cmd.github.io", "gist.githubusercontent.com", "jsonblob.com", "api.npoint.io", "json.extendsclass.com"]:
    print("CERT", h, "|", cert(h))
def req(method, url, body=None, headers=None):
    h = {"Content-Type": "application/json", "Accept": "application/json", "Origin": "https://rinanight11666-cmd.github.io"}
    h.update(headers or {})
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=20) as resp:
            return resp.status, dict(resp.headers), resp.read()[:200]
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()[:200]
    except Exception as e:
        return "ERR", {}, str(e).encode()
# jsonblob
st, hd, b = req("POST", "https://jsonblob.com/api/jsonBlob", {"test": 1})
print("JSONBLOB create", st, "| loc:", hd.get("Location"), "| cors:", hd.get("Access-Control-Allow-Origin"), "| expose:", hd.get("Access-Control-Expose-Headers"))
loc = hd.get("Location")
if loc:
    print("JSONBLOB put", req("PUT", loc, {"test": 2})[0], "| get", req("GET", loc)[0], req("GET", loc)[2])
    o = urllib.request.Request(loc, method="OPTIONS", headers={"Origin": "https://x.github.io", "Access-Control-Request-Method": "PUT", "Access-Control-Request-Headers": "content-type"})
    try:
        with urllib.request.urlopen(o, timeout=15) as r: print("JSONBLOB preflight", r.status, r.headers.get("Access-Control-Allow-Methods"), r.headers.get("Access-Control-Allow-Origin"))
    except Exception as e: print("JSONBLOB preflight ERR", e)
# extendsclass
st, hd, b = req("POST", "https://json.extendsclass.com/bin", {"test": 1})
print("EXTENDS create", st, b, "| cors:", hd.get("Access-Control-Allow-Origin"))
