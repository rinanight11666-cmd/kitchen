#!/usr/bin/env python3
"""Собирает каталог бесплатных русских аудиокниг LibriVox (общественное достояние) в audiobooks.json.

Источник — Internet Archive, коллекция librivoxaudio (там хранятся все записи LibriVox).
Каталог меняется редко, поэтому пересобирается раз в 7 дней (запускается из news.yml).
Только стандартная библиотека Python.
"""
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html import unescape

OUT = "audiobooks.json"
MAX_AGE_DAYS = 7
MAX_BOOKS = 200
UA = "Mozilla/5.0 (compatible; kitchen-dashboard/1.0)"
SEARCH = (
    "https://archive.org/advancedsearch.php?q="
    + urllib.parse.quote("collection:librivoxaudio AND (language:Russian OR language:rus)")
    + "&fl[]=identifier&fl[]=title&fl[]=creator&fl[]=subject&fl[]=downloads&sort[]=downloads+desc"
    + f"&rows={MAX_BOOKS}&output=json"
)


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read())


def as_text(v):
    if isinstance(v, list):
        v = ", ".join(str(x) for x in v)
    v = unescape(re.sub(r"<[^>]+>", " ", str(v or "")))  # в названиях глав встречаются HTML-теги
    return re.sub(r"\s+", " ", v).strip()


def track_no(f):
    m = re.match(r"\d+", str(f.get("track") or ""))
    if m:
        return int(m.group())
    m = re.search(r"_(\d+)_", f["name"])
    return int(m.group(1)) if m else 0


def chapters(identifier):
    meta = get_json(f"https://archive.org/metadata/{urllib.parse.quote(identifier)}")
    files = meta.get("files", [])
    # Лёгкий вариант (64 кбит/с) — для старого iPad и медленного Wi-Fi; если его нет — любой MP3
    mp3 = [f for f in files if f.get("format") == "64Kbps MP3"] or \
          [f for f in files if f["name"].lower().endswith(".mp3")]
    mp3.sort(key=lambda f: (track_no(f), f["name"]))
    out = []
    for i, f in enumerate(mp3):
        out.append({
            "t": as_text(f.get("title")) or f"Глава {i + 1}",
            "u": f"https://archive.org/download/{urllib.parse.quote(identifier)}/{urllib.parse.quote(f['name'])}",
        })
    return out


# Только фантастика: по жанру (subject) в каталоге LibriVox / Internet Archive
SCIFI = re.compile(r"science.?fiction|sci-?fi|фантаст|utopia|утопи", re.I)

# Подкасты с фантастикой: ищем в каталоге Apple Podcasts, он отдаёт официальный адрес RSS-ленты
# (что искать, жанр, кого принимать). Берём только проекты с понятным происхождением записей
# (сами студии, авторы и чтецы), а не случайные перезаливы чужих аудиокниг.
PODCAST_LOOKUP_IDS = [("1877655178", "scifi"), ("1566778856", "scifi")]
PODCAST_QUERIES = [
    ("Модель для сборки", "scifi", r"модель для сборки|mave"),
    ("Архив Вечности StoryCast", "scifi", r"storycast"),
    ("StoryCast Вне Времени", "scifi", r"storycast"),
    ("StoryCast Сила Безмолвия", "scifi", r"storycast"),
    ("StoryCast Обретённые Миры", "scifi", r"storycast"),
    ("Дмитрий RAY Страшные истории", "horror", r"\bray\b"),
    ("Самая страшная книга ССК", "horror", r"самая страшная|ССК"),
    ("У Холмов есть подкаст", "horror", r"холмов"),
]
MAX_EPISODES = 150


def find_podcasts():
    found = {}
    reqs = [(f"https://itunes.apple.com/lookup?id={i}", g, r".") for i, g in PODCAST_LOOKUP_IDS]
    reqs += [("https://itunes.apple.com/search?media=podcast&country=ru&limit=5&term=" + urllib.parse.quote(t), g, ok)
             for t, g, ok in PODCAST_QUERIES]
    for u, genre, ok in reqs:
        try:
            for r in get_json(u).get("results", []):
                who = r.get("artistName", "") + " " + r.get("collectionName", "")
                if r.get("feedUrl") and r["feedUrl"] not in found and re.search(ok, who, re.I):
                    found[r["feedUrl"]] = (r.get("collectionName", ""), r.get("artistName", ""), genre)
        except Exception as e:
            print(f"FAIL podcast search {u}: {e}")
    for f, (n, a, g) in found.items():
        print(f"     podcast [{g}]: {n} | {a} | {f}")
    return found


def ios9_url(u):
    """iOS 9 не доверяет сертификатам Let's Encrypt, а на них работает mave.digital (там почти все подкасты).
    Его файловый сервер отдаёт те же файлы по обычному http, без перенаправления, — даём iPad прямую http-ссылку."""
    m = re.match(r"https?://(?:api|cdn)\.mave\.digital/(.*)", u)
    return "http://cdn.mave.digital/" + m.group(1) if m else u


def episodes(feed_url):
    req = urllib.request.Request(feed_url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        root = ET.fromstring(r.read())
    out = []
    for item in root.iter("item"):
        enc = item.find("enclosure")
        title = item.findtext("title") or ""
        if enc is not None and enc.get("url") and "audio" in (enc.get("type") or "audio"):
            out.append({"t": as_text(title), "u": ios9_url(enc.get("url"))})
        if len(out) >= MAX_EPISODES:
            break
    return out


def main():
    # Возраст берём из самого файла: у файлов после git checkout дата изменения — всегда «сейчас»
    try:
        with open(OUT, encoding="utf-8") as f:
            old = json.load(f)
        if old.get("books") and time.time() - old.get("updatedTs", 0) < MAX_AGE_DAYS * 86400:
            print("audiobooks: каталог свежий, пропуск")
            return
    except Exception:
        pass
    try:
        docs = get_json(SEARCH)["response"]["docs"]
    except Exception as e:
        print(f"FAIL audiobooks search: {e}")
        return
    print(f"audiobooks: найдено {len(docs)}")
    docs = [d for d in docs if SCIFI.search(as_text(d.get("subject")) + " " + as_text(d.get("title")))]
    print(f"audiobooks: из них фантастика: {len(docs)}")
    books = []
    for d in docs:
        try:
            ch = chapters(d["identifier"])
        except Exception as e:
            print(f"FAIL {d['identifier']}: {e}")
            continue
        if not ch:
            continue
        title = re.sub(r"\s*\(.*?LibriVox.*?\)\s*$", "", as_text(d.get("title")), flags=re.I)
        books.append({"id": d["identifier"], "t": title, "a": as_text(d.get("creator")), "ch": ch})
    books.sort(key=lambda b: (b["a"], b["t"]))
    pods = []
    for feed, (name, author, genre) in find_podcasts().items():
        try:
            ep = episodes(feed)
            print(f"ok   podcast {name}: {len(ep)} выпусков")
            if ep:
                pods.append({"id": "pod:" + feed, "t": name, "a": author, "ch": ep, "pod": 1, "g": genre})
        except Exception as e:
            print(f"FAIL podcast {name}: {e}")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updatedTs": int(time.time()), "pods": pods, "books": books}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"ok   audiobooks: {len(books)} книг, {len(pods)} подкастов")


if __name__ == "__main__":
    main()
