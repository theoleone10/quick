#!/usr/bin/env python3
import datetime
import os
import json
import sys
import urllib.request

RECOLLECT_URL = (
    "https://api.recollect.net/api/places/{place}"
    "/services/225/events?nomerge=1&hide=reminder_only&after={after}&before={before}&locale=en-US"
)
DB_URL = "https://chores.waypass.ca/_quick/api/db/garbage/week"
UA = "chores-garbage/1"
LABELS = {
    "garbage": "⚫ Garbage",
    "twogarbage": "⚫ Garbage (2 bags)",
    "greenbin": "🟢 Green bin",
    "bluebox": "🔵 Blue box",
    "greybox": "⚪ Grey box",
}


def next_pickup(events, today):
    today_iso = today.isoformat() if isinstance(today, datetime.date) else today
    by_day = {}
    for ev in events:
        day = ev.get("day")
        if not day or day <= today_iso:
            continue
        for flag in ev.get("flags") or ():
            if flag.get("event_type") == "pickup" and flag.get("name"):
                names = by_day.setdefault(day, [])
                if flag["name"] not in names:
                    names.append(flag["name"])
    if not by_day:
        return None
    day = min(by_day)
    return day, by_day[day]


def run():
    today = datetime.date.today()
    after = today.isoformat()
    before = (today + datetime.timedelta(days=9)).isoformat()
    req = urllib.request.Request(
        RECOLLECT_URL.format(place=os.environ["RECOLLECT_PLACE"], after=after, before=before),
        headers={"User-Agent": UA},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    pickup = next_pickup(data.get("events", []), today)
    if pickup:
        day, names = pickup
        doc = {
            "day": day,
            "items": [LABELS.get(n, n) for n in names],
            "delayed": datetime.date.fromisoformat(day).weekday() != 2,
            "checked": after,
        }
    else:
        doc = {"day": None, "items": [], "delayed": False, "checked": after}

    put = urllib.request.Request(
        DB_URL,
        data=json.dumps(doc).encode("utf-8"),
        method="PUT",
        headers={"Content-Type": "application/json", "User-Agent": UA},
    )
    with urllib.request.urlopen(put, timeout=20):
        pass
    print(json.dumps(doc))


def test():
    tue = datetime.date(2026, 12, 15)
    wed_events = [
        {"day": "2026-12-15", "flags": [{"name": "garbage", "event_type": "pickup"}]},
        {"day": "2026-12-16", "flags": [{"name": "holiday"}]},
        {"day": "2026-12-16", "flags": [{"name": "greenbin", "event_type": "pickup"}, {"name": "garbage", "event_type": "pickup"}]},
        {"day": "2026-12-16", "flags": [{"name": "bluebox", "event_type": "pickup"}, {"name": "garbage", "event_type": "pickup"}]},
        {"day": "2026-12-23", "flags": [{"name": "greybox", "event_type": "pickup"}]},
    ]
    assert next_pickup(wed_events, tue) == ("2026-12-16", ["greenbin", "garbage", "bluebox"])

    thu_events = [
        {"day": "2026-12-16", "flags": [{"name": "holiday"}]},
        {"day": "2026-12-17", "flags": [{"name": "twogarbage", "event_type": "pickup"}, {"name": "greenbin", "event_type": "pickup"}]},
    ]
    assert next_pickup(thu_events, tue) == ("2026-12-17", ["twogarbage", "greenbin"])
    assert next_pickup([], tue) is None
    print("ok")


if __name__ == "__main__":
    test() if "--test" in sys.argv[1:] else run()
