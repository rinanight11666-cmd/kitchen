# ВРЕМЕННЫЙ скрипт: скачать корневые сертификаты Let's Encrypt с официального сайта и вывести отпечатки
import hashlib, urllib.request, os
os.makedirs("certs", exist_ok=True)
for name in ["isrgrootx1.der", "isrg-root-x2.der"]:
    data = urllib.request.urlopen("https://letsencrypt.org/certs/" + name, timeout=30).read()
    open("certs/" + name, "wb").write(data)
    print("CERT", name, len(data), "sha256:", hashlib.sha256(data).hexdigest())
# Отдаёт ли CDN файлы по http напрямую
u = "http://cdn.mave.digital/"
try:
    class NR(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    r = urllib.request.build_opener(NR).open(urllib.request.Request(u, method="HEAD"), timeout=15); print("CDNHTTP", r.status)
except urllib.error.HTTPError as e:
    print("CDNHTTP", e.code, e.headers.get("Location"))
except Exception as e:
    print("CDNHTTP ERR", e)
