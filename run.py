#!/usr/bin/env python3
"""Sacred Channel daily pipeline.
  python3 run.py --slot morning|night [--date YYYY-MM-DD] [--out DIR] [--fast]
      plans, downloads recitation, renders long + Short + thumbnails, writes DIR/post.json
  python3 run.py --record DIR      append DIR/post.json's plan to history.json after both posts are published
"""
import argparse, datetime as dt, json, os, random, re, sys, glob
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from sacred import audio, render
from sacred.plan import choose
from sacred.catalog import SURAH_NAME, HIJRI_MONTH

HIST = os.path.join(ROOT, "history.json")
BANK = json.load(open(os.path.join(ROOT, "data/yusufali.json")))
BANK.update(json.load(open(os.path.join(ROOT, "data/fixes.json"))))


def clean(t):
    t = t.replace("0 ye", "O ye").replace("“0 ", "“O ").replace('"0 ', '"O ').replace("[0 ", "[O ")
    t = re.sub(r"^0 ", "O ", t)
    t = re.sub(r"\s*,\s*-\s*", ", ", t); t = re.sub(r"\s*;\s*-\s*", "; ", t); t = re.sub(r"\s*:\s*-\s*", ": ", t)
    t = re.sub(r"\s+-\s*$", "", t); t = re.sub(r"[;,:]\s*$", lambda m: m.group(0).strip(), t)
    t = re.sub(r"\s+([.,;:!?’”])", r"\1", t); t = re.sub(r"\s{2,}", " ", t)
    t = t.replace('"', "“", 1) if t.count('"') == 1 and t.startswith('"') else t
    return t.strip().rstrip("-").strip()


def split_long(text, maxc=210):
    if len(text) <= maxc: return [text]
    parts = re.split(r"(?<=[;:.!?])\s+", text)
    out, cur = [], ""
    for p in parts:
        if cur and len(cur) + len(p) + 1 > maxc: out.append(cur); cur = p
        else: cur = (cur + " " + p).strip()
    if cur: out.append(cur)
    return out


def ref_of(key): return f"Surah {SURAH_NAME.get(int(key[:3]), int(key[:3]))} {int(key[:3])}:{int(key[3:])}"


def timeline(items, lead, gap):
    caps, t = [], lead
    for key, f, d in items:
        chunks = split_long(clean(BANK[key]))
        tot = sum(len(c) for c in chunks); s = t
        for c in chunks:
            e = s + d * len(c) / tot; caps.append(dict(a=s, e=e, text=c, ref=ref_of(key), key=key)); s = e
        t += d + gap
    return caps, t - gap


def ranges(items):
    """[(surah, first, last)] contiguous runs."""
    out = []
    for key, _, _ in items:
        s, v = int(key[:3]), int(key[3:])
        if out and out[-1][0] == s and out[-1][2] == v - 1: out[-1][2] = v
        else: out.append([s, v, v])
    return out


def fmt_ranges(rs): return ", ".join(f"{SURAH_NAME.get(s, s)} {s}:{a}" + (f"-{b}" if b != a else "") for s, a, b in rs)


HASHTAGS = "#Quran #QuranRecitation #Islam #Muslim #Allah #Quran_Tilawat #IslamicReminder #SacredChannel"
TAGS_BASE = ["quran", "quran recitation", "beautiful quran recitation", "abdul basit", "abdul basit abdus samad", "islam",
             "islamic reminder", "quran with english translation", "calm quran", "relaxing quran", "sacred channel", "muslim"]


def describe(plan, slot, rs, kind):
    th = plan["theme"]; ctx = plan["ctx"]
    hy, hm, hd = plan["hijri"]
    lines = [th["angle"].format(**ctx), ""]
    if plan["notes"]: lines += plan["notes"] + [""]
    lines += [f"📖 Recited: {fmt_ranges(rs)}",
              "🎙 Reciter: Sheikh Abdul Basit Abdus Samad (rahimahullah)",
              "📝 English meaning: Abdullah Yusuf Ali (1934 translation)",
              f"🗓 {hd} {HIJRI_MONTH[hm - 1]} {hy} AH (approx.)", ""]
    if kind == "long":
        lines += ["Put this on " + ("with your morning coffee, on your commute or as you get ready for the day." if slot == "morning"
                                    else "as you wind down, before you sleep, or while you rest your heart tonight."),
                  "No music — only the words of Allah.", ""]
    lines += ["🤍 Subscribe to Sacred Channel for new Quran recitations every morning and night.",
              "Share it — every person who listens is a reward for you, in shaa Allah.", "",
              "Photos: Unsplash (free licence).", "", HASHTAGS + (" #Shorts" if kind == "short" else "")]
    return "\n".join(lines)


def tags_for(plan, rs, slot):
    t = list(TAGS_BASE)
    for s, a, b in rs:
        n = SURAH_NAME.get(s)
        if n: t += [f"surah {n.lower()}", n.lower()]
    t += (["morning quran", "quran in the morning", "morning adhkar", "start your day with quran"] if slot == "morning"
          else ["quran for sleep", "night quran", "quran before sleep", "sleep quran recitation", "peaceful quran"])
    seen, out, total = set(), [], 0
    for x in t:
        if x not in seen and total + len(x) + 1 < 480: seen.add(x); out.append(x); total += len(x) + 1
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slot", choices=["morning", "night"])
    ap.add_argument("--date"); ap.add_argument("--out"); ap.add_argument("--fast", action="store_true")
    ap.add_argument("--record")
    a = ap.parse_args()
    history = json.load(open(HIST)) if os.path.exists(HIST) else []
    if a.record:
        p = json.load(open(os.path.join(a.record, "post.json")))
        history.append(p["history"]); json.dump(history[-400:], open(HIST, "w"), indent=1); print("recorded"); return
    tz = ZoneInfo("Europe/Belgrade")
    d = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(tz).date()
    slot = a.slot
    if any(h.get("date") == str(d) and h.get("slot") == slot for h in history) and not a.out:
        print(f"ALREADY POSTED {d} {slot} - nothing to do"); return
    out = a.out or os.path.join(ROOT, "out", f"{d}-{slot}")
    os.makedirs(out, exist_ok=True)
    plan = choose(d, slot, history)
    th = plan["theme"]; ctx = plan["ctx"]
    print("theme:", th["id"], "hijri:", plan["hijri"], "notes:", plan["notes"])
    target = 120 if a.fast else 580
    # ---------- long ----------
    # fallback passages keep every long video near 10 minutes if a theme's passages run short
    extra = [] if th["id"] == "kahf" else ([(36, 1, 83)] if slot == "morning" else [(67, 1, 30), (55, 1, 78)])
    extra = [x for x in extra if x not in th["passages"]]
    items = audio.verses(th["passages"] + extra, "murattal", target, start=plan["kahf_start"])
    INTRO, GAP, OUTRO = 6.0, 1.2, 7.0
    caps, end = timeline(items, INTRO, GAP)
    total = end + OUTRO
    audio.concat(items, GAP, f"{out}/long_audio.m4a", lead=INTRO, tail=OUTRO)
    rs = ranges(items)
    if th["id"] == "kahf": ctx["part"] = f" (Verses {rs[0][1]}-{rs[-1][2]})"
    rnd = random.Random(f"{d}{slot}")
    pool = sorted(glob.glob(os.path.join(ROOT, "images", slot, "*.jpg")))
    rnd.shuffle(pool)
    imgs = pool[:6]
    title = th["title"].format(**ctx)[:100]
    main_title = title.split("|")[0].strip()
    sub = ("Calm Morning Recitation" if slot == "morning" else "Peaceful Night Recitation") + "  ·  Sheikh Abdul Basit"
    outro_q = ("“Verily, with every difficulty there is relief.” — 94:6" if slot == "morning"
               else "“In the remembrance of Allah do hearts find satisfaction.” — 13:28")
    render.render(f"{out}/long.mp4", f"{out}/long_audio.m4a", caps, total, imgs, slot, False,
                  [(main_title,), (sub,)], [(outro_q,), ("Subscribe to Sacred Channel",)],
                  crf=26 if not a.fast else 30)
    badge = "MORNING" if slot == "morning" else "NIGHT"
    if th["id"] == "kahf": badge = "JUMU'AH"
    render.thumbnail(f"{out}/thumb_long.jpg", imgs[0], slot, main_title, sub.split("  ·  ")[0] + " · Abdul Basit", badge)
    # ---------- short ----------
    s, va, vb = th["short"]
    sp = [(s, va, vb)]
    sitems = audio.verses(sp, "mujawwad", 10 ** 6)
    style = "mujawwad"
    if sum(x[2] for x in sitems) + 1.0 * (len(sitems) - 1) > 80:
        sitems = audio.verses(sp, "murattal", 10 ** 6); style = "murattal"
    LEAD, SGAP, TAIL = 0.6, 0.8, 4.0
    scaps, send = timeline(sitems, LEAD, SGAP)
    stotal = send + TAIL
    audio.concat(sitems, SGAP, f"{out}/short_audio.m4a", lead=LEAD, tail=TAIL)
    srs = ranges(sitems)
    simgs = pool[6:9] or pool[:3]
    render.render(f"{out}/short.mp4", f"{out}/short_audio.m4a", scaps, stotal, simgs, slot, True,
                  [("",), ("",)], [("Follow for Quran every morning & night",), ("Sacred Channel",)],
                  top_hook=th["hook"], intro_len=0.0, outro_len=TAIL, crf=26, maxrate="2500k")
    render.thumbnail(f"{out}/thumb_short.jpg", simgs[0], slot, th["hook"], fmt_ranges(srs), badge, vertical=True)
    stitle = f"{th['hook']} | {fmt_ranges(srs)} #shorts"
    if len(stitle) > 100: stitle = f"{th['hook'][:70]} | Quran #shorts"
    post = dict(date=str(d), slot=slot, theme=th["id"],
                long=dict(file="long.mp4", thumb="thumb_long.jpg", title=title, description=describe(plan, slot, rs, "long"),
                          tags=tags_for(plan, rs, slot), seconds=round(total)),
                short=dict(file="short.mp4", thumb="thumb_short.jpg", title=stitle[:100],
                           description=describe(plan, slot, srs, "short"), tags=tags_for(plan, srs, slot)[:15], seconds=round(stotal)),
                history=dict(date=str(d), slot=slot, theme=th["id"], ranges=rs, short=srs,
                             kahf_start=plan["kahf_start"], kahf_next=(rs[-1][2] + 1) if th["id"] == "kahf" else None))
    json.dump(post, open(f"{out}/post.json", "w"), indent=1, ensure_ascii=False)
    for f in ("long.mp4", "short.mp4"):
        print(f, round(os.path.getsize(f"{out}/{f}") / 1e6, 1), "MB")
    print("OK", out)


if __name__ == "__main__":
    main()
