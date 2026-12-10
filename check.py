"""Star Cineplex watcher: sends a phone notification (ntfy) when
  - tickets open for a film (it becomes "Now Showing", so Buy Tickets appears), or
  - a new film is announced (Coming Soon).
Runs on GitHub Actions; remembers what it saw in state.json.
"""
import base64
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://api.kichole.com/catalog/api/movies?listing=active&orgId=0ab00001-0000-0000-0000-000000000001"
SITE = "https://starcineplex.com/movies/"
STATE = Path(__file__).with_name("state.json")
TOPIC = os.environ.get("NTFY_TOPIC", "").strip().lstrip("﻿")
BD = datetime.timezone(datetime.timedelta(hours=6))
MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]


def fetch_movies():
    req = urllib.request.Request(API, headers={"User-Agent": "Mozilla/5.0 (movie-alert)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if not isinstance(data, list):
        data = data.get("items") or data.get("data") or []
    out = {}
    for m in data:
        title = m.get("title") or {}
        out[m["slug"]] = {
            "name": title.get("en") or title.get("bn") or m["slug"],
            "now": bool(m.get("isNowShowing")),
            "date": m.get("localReleaseDate") or m.get("releaseDate") or "",
            "formats": m.get("formats") or [],
        }
    return out


def bn_date(iso):
    try:
        d = datetime.date.fromisoformat(iso[:10])
        return f"{d.day} {MONTHS[d.month - 1]}"
    except ValueError:
        return ""


def notify(title, message, slug, tags):
    if not TOPIC:
        print("NOTIFY (no topic set):", title, "|", message)
        return
    # plain publish: message in the body, the rest in headers (Bangla title RFC 2047-encoded)
    headers = {
        "Title": "=?UTF-8?B?" + base64.b64encode(title.encode()).decode() + "?=",
        "Tags": ",".join(tags),
        "Click": SITE + slug if slug else "https://starcineplex.com/",
        "Priority": "4",
        "Content-Type": "text/plain; charset=utf-8",
    }
    for attempt in range(3):
        try:
            req = urllib.request.Request("https://ntfy.sh/" + TOPIC, data=message.encode(), headers=headers)
            urllib.request.urlopen(req, timeout=30).read()
            print("sent:", title)
            return
        except urllib.error.HTTPError as e:
            print("ntfy error:", e.code, e.read().decode(errors="replace"))
            if e.code < 500:
                raise
        except OSError as e:
            print("ntfy network error:", e)
        time.sleep(5)
    raise RuntimeError("could not reach ntfy")


def main():
    movies = fetch_movies()
    if not movies:
        sys.exit("empty movie list - site may have changed")
    first_run = not STATE.exists()
    old = {} if first_run else json.loads(STATE.read_text(encoding="utf-8")).get("movies", {})

    if first_run:
        showing = [m["name"] for m in movies.values() if m["now"]]
        notify("✅ মুভি নজরদারি চালু হয়েছে",
               f"Star Cineplex-এ নতুন টিকিট ছাড়লেই এখানে জানাবো।\nএখন চলছে: {', '.join(showing) or 'কিছু না'}", "", ["popcorn"])

    for slug, m in movies.items():
        was = old.get(slug)
        fmt = " / ".join(m["formats"])
        if m["now"] and not (was and was["now"]) and not first_run:
            when = bn_date(m["date"])
            notify(f"🎟 টিকিট ছাড়া হয়েছে: {m['name']}",
                   f"{m['name']} ({fmt})-এর টিকিট এখন কেনা যাচ্ছে" + (f", মুক্তি {when}" if when else "") + "।\nচাপ দিলে টিকিটের পেজ খুলবে।",
                   slug, ["tickets"])
        elif not was and not m["now"] and not first_run:
            when = bn_date(m["date"])
            notify(f"🎬 নতুন মুভি আসছে: {m['name']}",
                   f"Star Cineplex-এ Coming Soon-এ যোগ হয়েছে" + (f", মুক্তি {when}" if when else "") + "। টিকিট ছাড়লে আবার জানাবো।",
                   slug, ["clapper"])

    # the ISO week keeps the file changing at least weekly, so GitHub never pauses the schedule for inactivity
    week = datetime.datetime.now(BD).strftime("%G-W%V")
    STATE.write_text(json.dumps({"week": week, "movies": movies}, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    print(f"checked {len(movies)} films, {sum(m['now'] for m in movies.values())} now showing")


if __name__ == "__main__":
    main()
