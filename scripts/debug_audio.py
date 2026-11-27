# ВРЕМЕННЫЙ скрипт: отдаёт ли cdn.mave.digital файлы выпусков по http без перенаправления на https
import json, urllib.request, urllib.parse
class NR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
op = urllib.request.build_opener(NR)
d = json.load(open("audiobooks.json", encoding="utf-8"))
for p in d["pods"][:9]:
    u = p["ch"][0]["u"]
    try:
        op.open(urllib.request.Request(u, method="HEAD"), timeout=15); loc = u
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location") or u
    same = urllib.parse.urlparse(loc).path == urllib.parse.urlparse(u).path
    http = "http://" + loc.split("://", 1)[1]
    try:
        r = op.open(urllib.request.Request(http, method="HEAD"), timeout=15)
        res = (r.status, r.headers.get("Content-Type"), r.headers.get("Content-Length"))
    except urllib.error.HTTPError as e:
        res = (e.code, e.headers.get("Location"))
    except Exception as e:
        res = ("ERR", str(e))
    print("CHK", p["t"][:25], "| api->cdn same path:", same, "| http cdn:", res)
