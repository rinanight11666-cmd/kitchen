# ВРЕМЕННЫЙ скрипт: куда ведут ссылки на выпуски подкастов, чей сертификат, работает ли http
import json, socket, ssl, urllib.request, urllib.parse
d = json.load(open("audiobooks.json", encoding="utf-8"))
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
op = urllib.request.build_opener(NoRedirect)
def chain(url):
    out = []
    for _ in range(6):
        try:
            r = op.open(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"}), timeout=20)
            out.append((r.status, url, r.headers.get("Content-Type"))); break
        except urllib.error.HTTPError as e:
            out.append((e.code, url, e.headers.get("Location")))
            if e.code in (301, 302, 303, 307, 308) and e.headers.get("Location"):
                url = urllib.parse.urljoin(url, e.headers["Location"]); continue
            break
        except Exception as e:
            out.append(("ERR", url, str(e))); break
    return out
def issuer(host):
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=10) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                c = t.getpeercert(); return dict(x[0] for x in c["issuer"]).get("organizationName"), t.version()
    except Exception as e:
        return str(e)
for p in d["pods"]:
    u = p["ch"][0]["u"]
    print("POD", p["t"][:30])
    for st, url, info in chain(u):
        h = urllib.parse.urlparse(url).netloc
        print("   ", st, url[:110], "|", (info or "")[:60], "|", issuer(h) if url.startswith("https") else "-")
    hu = "http://" + u.split("://", 1)[1]
    print("    http-variant:", [(s, x[:70]) for s, x, _ in chain(hu)][:3])
