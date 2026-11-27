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
from urllib.parse import urljoin
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from html import unescape

FEEDS = {
    "spb": [
        ("Фонтанка", "https://www.fontanka.ru/rss-feeds/rss.xml"),
        ("Фонтанка", "https://www.fontanka.ru/fontanka.rss"),
        ("АиФ Петербург", "https://spb.aif.ru/rss/all.php"),
    ],
    "sci": [
        # «В мире науки» выпускаться перестал в 2022 году (на v-mire-nauki.ru только старые заметки),
        # поэтому — живые научные издания. Для каждого: адрес ленты, а запасной — главная (лента ищется на ней).
        ("N+1", "https://nplus1.ru/rss"),
        ("N+1", "https://nplus1.ru/"),
        ("Научная Россия", "https://scientificrussia.ru/rss"),
        ("Научная Россия", "https://scientificrussia.ru/"),
        ("Наука и жизнь", "https://www.nkj.ru/rss/"),
        ("Наука и жизнь", "https://www.nkj.ru/"),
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


def discover(raw, base):
    """Ищет на HTML-странице ссылку на RSS/Atom-ленту (<link rel="alternate" type="application/rss+xml">)."""
    html = raw.decode("utf-8", "ignore")
    for tag in re.findall(r"<link[^>]+>", html, re.I):
        if re.search(r"application/(rss|atom)\+xml", tag, re.I):
            m = re.search(r'href=["\']([^"\']+)', tag, re.I)
            if m:
                return urljoin(base, unescape(m.group(1)))
    return None


def scrape_links(raw, src):
    """Заголовки материалов со страницы сайта: ссылки вида /news/details/… и /articles/details/…"""
    html = raw.decode("utf-8", "ignore")
    items, seen = [], set()
    for href, text in re.findall(r'<a[^>]+href=["\']([^"\']*/(?:news|articles)/details/[^"\']+)["\'][^>]*>(.*?)</a>', html, re.I | re.S):
        title = clean(text)
        if len(title) < 15 or href in seen:
            continue
        seen.add(href)
        items.append({"t": title, "d": "", "src": src, "ts": 0})
    return items


def load_feed(url, src):
    raw = get(url)
    try:
        items = parse_feed(raw, src)
        if items:
            return items
    except ET.ParseError:
        pass
    feed_url = discover(raw, url)  # не лента — возможно, HTML-страница со ссылкой на ленту
    if not feed_url:
        items = scrape_links(raw, src)  # ленты нет — берём заголовки материалов прямо со страницы
        if items:
            print(f"     ленты нет, взято со страницы: {len(items)}")
            return items
        raise ValueError("не лента, и ни ленты, ни материалов на странице не найдено")
    print(f"     найдена лента: {feed_url}")
    return parse_feed(get(feed_url), src)


def collect(category, old):
    items, seen_src = [], set()
    for src, url in FEEDS[category]:
        if src in seen_src:  # запасной адрес того же источника нужен, только если основной не ответил
            continue
        try:
            got = load_feed(url, src)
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
        "sci": collect("sci", old),
        "weather": weather(old),
    }
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
