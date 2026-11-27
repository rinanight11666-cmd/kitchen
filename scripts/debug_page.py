# ВРЕМЕННЫЙ скрипт: печатает текст двух служебных заметок с sciam.ru
import re, urllib.request
from html import unescape
for path in ["/news/details/prekrashhaetsya-vypusk-zhurnala-v-mire-naukiscientific-american",
             "/news/details/pereezd-sajta-na-novyj-domen"]:
    try:
        req = urllib.request.Request("http://sciam.ru" + path, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
        body = re.sub(r"(?is)<(script|style|nav|header|footer).*?</\1>", " ", html)
        text = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", body)))
        i = text.find("Новости")
        print("PAGE", path, "::", text[max(0, i):i + 2500])
        print("LINKS", [h for h in set(re.findall(r'href=["\']([^"\']+)', html)) if "sciam" not in h and h.startswith("http")][:30])
    except Exception as e:
        print("PAGE", path, "ERROR", e)
