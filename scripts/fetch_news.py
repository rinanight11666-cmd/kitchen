#!/usr/bin/env python3
"""Собирает новости (RSS) и погоду в Петербурге в news.json для кухонного дашборда.

Запускается GitHub Actions по расписанию (.github/workflows/news.yml).
Только стандартная библиотека Python — ничего ставить не нужно.
Если какой-то источник не ответил, он просто пропускается; если не ответил
ни один источник рубрики, остаются новости из прошлого news.json.
"""
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from html import unescape

FEEDS = {
    "spb": [
        ("Фонтанка", "https://www.fontanka.ru/rss-feeds/rss.xml"),
        ("Фонтанка", "https://www.fontanka.ru/fontanka.rss"),
        ("Деловой Петербург", "https://www.dp.ru/rss"),
        ("Петербургский дневник", "https://spbdnevnik.ru/rss"),
        ("АиФ Петербург", "https://spb.aif.ru/rss/all.php"),
    ],
    "tech": [
        ("Хабр", "https://habr.com/ru/rss/news/?fl=ru"),
        ("3DNews", "https://3dnews.ru/news/rss/"),
        ("iXBT", "https://www.ixbt.com/export/news.rss"),
    ],
}
PER_CATEGORY = 20
WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast?latitude=59.94&longitude=30.31"
    "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m"
    "&hourly=temperature_2m,weather_code,precipitation_probability"
    "&daily=temperature_2m_max,temperature_2m_min,weather_code,precipitation_probability_max,sunrise,sunset"
    "&wind_speed_unit=ms&timezone=Europe%2FMoscow&forecast_days=2"
)
UA = "Mozilla/5.0 (compatible; kitchen-dashboard/1.0)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def clean(text, limit=None):
    text = unescape(re.sub(r"<[^>]+>", " ", text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0] + "…"
    return text


def to_ts(value):
    if not value:
        return 0
    try:
        return int(parsedate_to_datetime(value).timestamp())  # RSS: RFC 822
    except Exception:
        pass
    try:
        return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())  # Atom: ISO 8601
    except Exception:
        return 0


def parse_feed(raw, src):
    root = ET.fromstring(raw)
    items = []
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        f = {}
        for ch in el:
            f[ch.tag.split("}")[-1]] = ch.text or ""
        title = clean(f.get("title"))
        if not title:
            continue
        items.append({
            "t": title,
            "d": clean(f.get("description") or f.get("summary") or f.get("content"), 600),
            "src": src,
            "ts": to_ts(f.get("pubDate") or f.get("published") or f.get("updated") or f.get("date")),
        })
    return items


def collect(category, old):
    items, seen_src = [], set()
    for src, url in FEEDS[category]:
        if src in seen_src:  # запасной адрес того же источника нужен, только если основной не ответил
            continue
        try:
            got = parse_feed(get(url), src)
            if got:
                items += got[:PER_CATEGORY]
                seen_src.add(src)
                print(f"ok   {category}: {src} ({len(got)})")
        except Exception as e:
            print(f"FAIL {category}: {src} {url}: {e}")
    if not items:
        print(f"keep {category}: старые новости")
        return old.get(category, [])
    uniq, titles = [], set()
    for it in sorted(items, key=lambda x: x["ts"], reverse=True):
        key = it["t"].lower()
        if key not in titles:
            titles.add(key)
            uniq.append(it)
    return uniq[:PER_CATEGORY]


def weather(old):
    try:
        w = json.loads(get(WEATHER_URL))
        print("ok   weather")
        return {"current": w["current"], "hourly": w["hourly"], "daily": w["daily"]}
    except Exception as e:
        print(f"FAIL weather: {e}")
        return old.get("weather")


def main():
    try:
        with open("news.json", encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        old = {}
    out = {
        "updatedTs": int(time.time()),
        "spb": collect("spb", old),
        "tech": collect("tech", old),
        "weather": weather(old),
    }
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
