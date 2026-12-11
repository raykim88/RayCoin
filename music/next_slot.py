#!/usr/bin/env python3
"""Print seconds to sleep before the next step of the Shorts chain, and whether that step picks.
Slots: 08:07 12:07 18:07 22:07 KST. A job may run at most 6 h, so long gaps are split (sleep 5.5 h, then hand over)."""
import datetime
now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=9)
slots = []
for d in range(2):
    day = (now + datetime.timedelta(days=d)).date()
    for h in (8, 12, 18, 22):
        slots.append(datetime.datetime.combine(day, datetime.time(h, 7)))
nxt = min(t for t in slots if t > now + datetime.timedelta(minutes=2))
wait = (nxt - now).total_seconds()
cap = 5.5 * 3600
print(int(min(wait, cap)), "pick" if wait <= cap else "relay", nxt.strftime("%Y-%m-%d %H:%M"))
