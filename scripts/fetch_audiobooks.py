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

OUT = "audiobooks.json"
MAX_AGE_DAYS = 7
MAX_BOOKS = 200
UA = "Mozilla/5.0 (compatible; kitchen-dashboard/1.0)"
SEARCH = (
    "https://archive.org/advancedsearch.php?q="
    + urllib.parse.quote("collection:librivoxaudio AND (language:Russian OR language:rus)")
    + "&fl[]=identifier&fl[]=title&fl[]=creator&fl[]=downloads&sort[]=downloads+desc"
    + f"&rows={MAX_BOOKS}&output=json"
)


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read())


def as_text(v):
    if isinstance(v, list):
        v = ", ".join(str(x) for x in v)
    return re.sub(r"\s+", " ", str(v or "")).strip()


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
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"updatedTs": int(time.time()), "books": books}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"ok   audiobooks: {len(books)} книг")


if __name__ == "__main__":
    main()
