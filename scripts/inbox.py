#!/usr/bin/env python3
"""Зашифрованные «входящие» кухонного экрана (inbox.json).

Claude (или вы) добавляет сюда заметки, важные даты и напоминания; дашборд на iPad
скачивает файл со своего сайта, расшифровывает паролем и вливает записи в свои данные
(а оттуда они уходят в гист). Репозиторий публичный, поэтому файл зашифрован.
Схема шифрования описана в inbox-crypto.js.

Пароль берётся из переменной окружения KITCHEN_INBOX_PASSWORD.

  python3 -I scripts/inbox.py init                       # создать пустой файл (новая соль)
  python3 -I scripts/inbox.py show                       # показать содержимое
  python3 -I scripts/inbox.py add-note "Купить молоко" [--color 0-5]
  python3 -I scripts/inbox.py add-date "ДР Оли" 1990-03-12 [--once] [--icon 🎂]
  python3 -I scripts/inbox.py add-rem "Позвонить маме" 19:30 [--daily]
  python3 -I scripts/inbox.py edit notes|dates|rems ID [--text …] [--date …] [--time …] [--color N] [--icon …] [--yearly|--once] [--daily|--no-daily]
  python3 -I scripts/inbox.py del notes|dates|rems ID     # удалить (и на iPad тоже)
  python3 -I scripts/inbox.py prune                      # убрать прошедшие разовые даты и старые разовые напоминания
"""
import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import random
import secrets
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "inbox.json")
ITER = 10000
ICONS = ["🎂", "💍", "🎉", "⭐", "🏥", "✈️"]
MSK = dt.timezone(dt.timedelta(hours=3))


def _h(key, msg):
    return hmac.new(key, msg, hashlib.sha256).digest()


def keys(password, salt, it):
    k = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, it, 32)
    return _h(k, b"enc"), _h(k, b"mac")


def stream(enc_key, nonce, data):
    out = bytearray()
    for i in range(0, len(data), 32):
        ks = _h(enc_key, nonce + (i // 32).to_bytes(4, "big"))
        out += bytes(a ^ b for a, b in zip(data[i:i + 32], ks))
    return bytes(out)


def encrypt(obj, password, salt, it=ITER):
    enc_key, mac_key = keys(password, salt, it)
    nonce = secrets.token_bytes(16)
    ct = stream(enc_key, nonce, json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "iter": it, "salt": b(salt), "nonce": b(nonce), "ct": b(ct), "mac": b(_h(mac_key, nonce + ct))}


def decrypt(box, password):
    salt, nonce, ct = (base64.b64decode(box[k]) for k in ("salt", "nonce", "ct"))
    enc_key, mac_key = keys(password, salt, box["iter"])
    if not hmac.compare_digest(_h(mac_key, nonce + ct), base64.b64decode(box["mac"])):
        sys.exit("Неверный пароль или файл повреждён")
    return json.loads(stream(enc_key, nonce, ct).decode("utf-8"))


def password():
    p = os.environ.get("KITCHEN_INBOX_PASSWORD")
    if not p:
        sys.exit("Задайте пароль в переменной KITCHEN_INBOX_PASSWORD")
    return p


def load():
    with open(PATH, encoding="utf-8") as f:
        box = json.load(f)
    return box, decrypt(box, password())


def store(data, box):
    out = encrypt(data, password(), base64.b64decode(box["salt"]), box["iter"])
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
        f.write("\n")


def new_id():
    # Как в index.html: миллисекунды × 100 + случайное число
    return int(time.time() * 1000) * 100 + random.randrange(100)


def now_ms():
    return int(time.time() * 1000)


def find(data, kind, rid):
    for r in data.setdefault(kind, []):
        if r["id"] == rid:
            return r
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("show")
    sub.add_parser("prune")
    p = sub.add_parser("add-note"); p.add_argument("text"); p.add_argument("--color", type=int)
    p = sub.add_parser("add-date"); p.add_argument("text"); p.add_argument("date")
    p.add_argument("--once", action="store_true"); p.add_argument("--icon", default=ICONS[0])
    p = sub.add_parser("add-rem"); p.add_argument("text"); p.add_argument("time"); p.add_argument("--daily", action="store_true")
    p = sub.add_parser("edit"); p.add_argument("kind", choices=["notes", "dates", "rems"]); p.add_argument("id", type=int)
    for f in ("--text", "--date", "--time", "--icon"):
        p.add_argument(f)
    p.add_argument("--color", type=int)
    p.add_argument("--yearly", dest="yearly", action="store_true", default=None)
    p.add_argument("--once", dest="yearly", action="store_false")
    p.add_argument("--daily", dest="daily", action="store_true", default=None)
    p.add_argument("--no-daily", dest="daily", action="store_false")
    p = sub.add_parser("del"); p.add_argument("kind", choices=["notes", "dates", "rems"]); p.add_argument("id", type=int)
    a = ap.parse_args()

    if a.cmd == "init":
        if os.path.exists(PATH):
            sys.exit("inbox.json уже есть")
        store({"notes": [], "rems": [], "dates": [], "tomb": {}},
              {"salt": base64.b64encode(secrets.token_bytes(16)).decode(), "iter": ITER})
        print("Создан пустой inbox.json")
        return

    box, data = load()
    for k in ("notes", "rems", "dates"):
        data.setdefault(k, [])
    data.setdefault("tomb", {})

    if a.cmd == "show":
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return
    if a.cmd == "add-note":
        r = {"id": new_id(), "text": a.text, "color": a.color if a.color is not None else random.randrange(6), "u": now_ms()}
        data["notes"].append(r)
    elif a.cmd == "add-date":
        dt.date.fromisoformat(a.date)
        r = {"id": new_id(), "text": a.text, "date": a.date, "yearly": not a.once, "icon": a.icon, "u": now_ms()}
        data["dates"].append(r)
    elif a.cmd == "add-rem":
        hh, mm = a.time.split(":"); t = "%02d:%02d" % (int(hh), int(mm))
        n = dt.datetime.now(MSK)
        # Как на iPad: если время сегодня уже прошло, напоминание сработает завтра
        last = n.strftime("%Y-%m-%d") if t <= n.strftime("%H:%M") else ""
        r = {"id": new_id(), "text": a.text, "time": t, "daily": a.daily, "last": last, "u": now_ms()}
        data["rems"].append(r)
    elif a.cmd == "edit":
        r = find(data, a.kind, a.id)
        if r is None:
            # Запись создана на iPad: в inbox её нет, кладём новую версию с тем же id — она победит по времени u
            # Запись целиком заменит ту, что на iPad, поэтому нужны все её поля
            need = {"notes": ["text"], "dates": ["text", "date"], "rems": ["text", "time"]}[a.kind]
            if any(getattr(a, f) is None for f in need):
                sys.exit("Записи нет во входящих: для правки записи с iPad укажите " + ", ".join("--" + f for f in need))
            r = {"notes": {"color": 0}, "dates": {"yearly": True, "icon": ICONS[0]},
                 "rems": {"daily": False, "last": ""}}[a.kind]
            r["id"] = a.id
            data[a.kind].append(r)
        for f in ("text", "date", "time", "icon", "color", "yearly", "daily"):
            v = getattr(a, f)
            if v is not None:
                r[f] = v
        r["u"] = now_ms()
    elif a.cmd == "del":
        data[a.kind] = [r for r in data[a.kind] if r["id"] != a.id]
        data["tomb"]["%s:%d" % (a.kind, a.id)] = now_ms()
        r = {"id": a.id}
    elif a.cmd == "prune":
        today = dt.datetime.now(MSK).strftime("%Y-%m-%d")
        before = len(data["dates"]) + len(data["rems"])
        data["dates"] = [d for d in data["dates"] if d.get("yearly") or d["date"] >= today]
        # Разовое напоминание срабатывает в течение суток после добавления
        data["rems"] = [m for m in data["rems"] if m.get("daily") or m["u"] > now_ms() - 2 * 86400000]
        r = {"removed": before - len(data["dates"]) - len(data["rems"])}
    store(data, box)
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()
