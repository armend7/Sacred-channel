"""Decide what to post for a slot, from the date, the Hijri calendar and the posting history."""
import datetime as dt, json, random
from hijri_converter import Gregorian
from .catalog import THEMES, BY_ID, HIJRI_MONTH

SACRED_MONTHS = {1, 7, 11, 12}
WEEKDAY = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def hijri(d):
    h = Gregorian(d.year, d.month, d.day).to_hijri()
    return h.year, h.month, h.day


def notes_for(d, slot, hy, hm, hd):
    """Short, factual calendar reminders for the description."""
    n = []
    wd = d.weekday()
    if slot == "morning":
        if wd in (0, 3):
            n.append(f"Today is {WEEKDAY[wd]} — the Prophet ﷺ used to fast on Mondays and Thursdays (Tirmidhi).")
        if wd == 4:
            n.append("Jumu'ah Mubarak — increase your salawat upon the Prophet ﷺ today and read Surah Al-Kahf.")
        if hd in (13, 14, 15) and hm != 9:
            n.append("These are the White Days (Ayyam al-Bid) — the Sunnah of fasting the 13th, 14th and 15th of the Hijri month.")
    else:
        if wd in (6, 2):
            n.append(f"Tomorrow is {WEEKDAY[(wd + 1) % 7]} — a Sunnah day of fasting. Make your intention tonight.")
        if wd == 3:
            n.append("Tonight is the night before Jumu'ah — send abundant salawat upon the Prophet ﷺ.")
        if hd in (12, 13, 14) and hm != 9:
            n.append("Tomorrow is one of the White Days (Ayyam al-Bid) — a beautiful day to fast.")
    if hm in SACRED_MONTHS:
        n.append(f"We are in {HIJRI_MONTH[hm - 1]}, one of the four sacred months.")
    return n


def choose(d, slot, history):
    hy, hm, hd = hijri(d)
    used = [h["theme"] for h in history if h.get("slot") == slot]
    ctx = dict(month=HIJRI_MONTH[hm - 1], day=hd, part="")
    theme = None
    if hm == 9 and slot == "morning":
        theme = BY_ID["ramadan"]
    elif hm == 12 and hd <= 10 and slot == "morning":
        theme = BY_ID["dhulhijjah"]
    elif hm == 1 and hd in (9, 10) and slot == "morning":
        theme = BY_ID["ashura"]
    elif d.weekday() == 4 and slot == "morning":
        theme = BY_ID["kahf"]
    elif slot == "night" and hm in SACRED_MONTHS and hd == 1:
        theme = BY_ID["sacred_month"]
    if theme is None:
        pool = [t for t in THEMES if t["slot"] == slot]
        # least recently used first; random tie-break seeded by date so a re-run picks the same theme
        def last(t):
            return max([i for i, u in enumerate(used) if u == t["id"]], default=-1)
        rnd = random.Random(f"{d}{slot}")
        pool.sort(key=lambda t: (last(t), rnd.random()))
        theme = pool[0]
    start = None
    if theme["id"] == "kahf":
        nxt = next((h.get("kahf_next") for h in reversed(history) if h.get("kahf_next")), 1)
        if nxt > 110: nxt = 1
        start = nxt
    return dict(theme=theme, ctx=ctx, hijri=(hy, hm, hd), notes=notes_for(d, slot, hy, hm, hd), kahf_start=start)
