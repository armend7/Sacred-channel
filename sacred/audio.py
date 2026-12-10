"""Per-verse recitation of Sheikh Abdul Basit Abdus Samad (archive.org item dhikr-alhuda-abdulbasit-hafs)."""
import os, subprocess, time, urllib.request

BASE = "https://archive.org/download/dhikr-alhuda-abdulbasit-hafs/{style}_128kb.zip/{key}.m4a"
CACHE = os.environ.get("SACRED_CACHE", "/tmp/sacred_audio")


def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", f]).decode())


def fetch(key, style="murattal"):
    os.makedirs(f"{CACHE}/{style}", exist_ok=True)
    f = f"{CACHE}/{style}/{key}.m4a"
    if not os.path.exists(f) or os.path.getsize(f) < 2000:
        for attempt in range(4):
            try:
                urllib.request.urlretrieve(BASE.format(style=style, key=key), f + ".part")
                os.replace(f + ".part", f)
                break
            except Exception:
                if attempt == 3: raise
                time.sleep(3 * (attempt + 1))
    return f


def verses(passages, style, target, start=None, limit=None):
    """Walk passages verse by verse until `target` seconds are reached. Returns [(key, file, seconds)]."""
    out, total = [], 0.0
    for (s, a, e) in passages:
        if start and s == passages[0][0]: a = max(a, start)
        for v in range(a, e + 1):
            key = f"{s:03d}{v:03d}"
            f = fetch(key, style); d = dur(f)
            out.append((key, f, d)); total += d + 1.0
            if total >= target: return out
            if limit and total >= limit: return out
    return out


def concat(items, gap, path, lead=0.0, tail=0.0):
    """Join verse files with silence gaps; loudness-normalised AAC."""
    lst = path + ".txt"
    sil = path + ".sil.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-t", str(gap), sil], check=True)
    lead_f = path + ".lead.wav"; tail_f = path + ".tail.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(max(lead, 0.05)), lead_f], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(max(tail, 0.05)), tail_f], check=True)
    wavs = []
    for i, (k, f, d) in enumerate(items):
        w = f"{path}.{i}.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f, "-ar", "44100", "-ac", "2", w], check=True)
        wavs.append(w)
    with open(lst, "w") as fh:
        fh.write(f"file '{lead_f}'\n")
        for i, w in enumerate(wavs):
            fh.write(f"file '{w}'\n")
            if i < len(wavs) - 1: fh.write(f"file '{sil}'\n")
        fh.write(f"file '{tail_f}'\n")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-af", "aecho=0.8:0.6:60:0.08,loudnorm=I=-15:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "128k", path], check=True)
    for w in wavs + [sil, lst, lead_f, tail_f]: os.remove(w)
    # exact silence/verse lengths after resampling
    return [dur_w for dur_w in (d for (_, _, d) in items)]
