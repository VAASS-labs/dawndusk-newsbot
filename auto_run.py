"""Scheduled entry point. GitHub may skip or delay timers, so the workflow starts this
every 15 minutes around each slot; the first run that gets through posts the slot and
records it in state/slots.json, and later runs see it and exit.
A slot can be started up to 35 minutes early and up to 90 minutes late."""
import json, os, subprocess, sys
from datetime import datetime, timedelta, timezone

import main

HERE = os.path.dirname(os.path.abspath(__file__))
DONE = os.path.join(HERE, "state", "slots.json")
IST = timezone(timedelta(minutes=int(os.getenv("UTC_OFFSET_MINUTES", "330"))))
EARLY, LATE = timedelta(minutes=35), timedelta(minutes=90)


def pending(now, done):
    out = []
    for name, label, hh, mm, _ in main.SLOTS:
        for day in (-1, 0, 1):
            t = (now + timedelta(days=day)).replace(hour=hh, minute=mm, second=0, microsecond=0)
            stamp = t.strftime("%Y%m%d_") + name
            if t - EARLY <= now <= t + LATE and stamp not in done:
                out.append((t, name, stamp))
    return sorted(out)


def main_auto():
    now = datetime.now(IST)
    done = json.load(open(DONE)) if os.path.exists(DONE) else []
    todo = pending(now, done)
    if not todo:
        print(f"[skip] {now:%d %b %H:%M} IST: no slot waiting (already posted, or not in a window).")
        return 0
    t, name, stamp = todo[-1]
    print(f"[go] posting slot {stamp} (target {t:%H:%M} IST)")
    rc = subprocess.call([sys.executable, "main.py", "--slot", name], cwd=HERE)
    if rc == 0 and os.path.exists(os.path.join(HERE, "output", stamp + ".jpg")):
        os.makedirs(os.path.dirname(DONE), exist_ok=True)
        json.dump((done + [stamp])[-40:], open(DONE, "w"))
        print(f"[ok] recorded {stamp}")
    else:
        print(f"[warn] slot {stamp} not recorded (exit code {rc}); a later run will retry.")
    return rc


if __name__ == "__main__":
    sys.exit(main_auto())
