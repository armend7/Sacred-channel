"""Verse-synced video renderer (long 16:9 and Short 9:16) + thumbnails."""
import math, os, subprocess
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "fonts")
SERIF = os.path.join(FONTS, "Lora-Variable.ttf")
SANS = os.path.join(FONTS, "Poppins-Bold.ttf")
GOLD = (240, 200, 115)
MOODS = {
    "morning": dict(gain=0.74, tint=(1.05, 1.0, 0.93), sat=0.85, text=(255, 252, 245), accent=(250, 214, 140)),
    "night": dict(gain=0.52, tint=(0.93, 0.97, 1.08), sat=0.72, text=(246, 242, 234), accent=(236, 196, 120)),
}


def lora(sz, w="Medium"):
    f = ImageFont.truetype(SERIF, sz)
    try: f.set_variation_by_name(w)
    except Exception: pass
    return f


def sans(sz): return ImageFont.truetype(SANS, sz)


def wrap(txt, f, maxw):
    lines, cur = [], ""
    for wd in txt.split():
        tr = (cur + " " + wd).strip()
        if f.getlength(tr) <= maxw or not cur: cur = tr
        else: lines.append(cur); cur = wd
    lines.append(cur); return lines


def load_img(path, W, H, mood, sc=1.14):
    m = MOODS[mood]
    im = cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2RGB).astype(np.float32)
    h, w = im.shape[:2]; s = max(W * sc / w, H * sc / h)
    im = cv2.resize(im, (int(w * s) + 1, int(h * s) + 1), interpolation=cv2.INTER_AREA)
    y0, x0 = (im.shape[0] - int(H * sc)) // 2, (im.shape[1] - int(W * sc)) // 2
    im = im[y0:y0 + int(H * sc), x0:x0 + int(W * sc)]
    lum = im.mean(axis=2, keepdims=True)
    im = (im * m["sat"] + lum * (1 - m["sat"])) * np.array(m["tint"], np.float32) * m["gain"]
    return np.clip(im, 0, 255).astype(np.float32)


def vignette(W, H, k=0.55):
    xx = np.linspace(-1, 1, W)[None, :]; yy = np.linspace(-1, 1, H)[:, None]
    return (1 - k * np.clip((xx ** 2 + yy ** 2) / 2, 0, 1) ** 1.2)[..., None].astype(np.float32)


def view(im, W, H, u, k):
    BH, BW = im.shape[:2]
    z = 1.0 + 0.12 * u if k % 2 == 0 else 1.12 - 0.12 * u
    vw, vh = BW / z, BH / z
    x0 = (BW - vw) * (0.5 + 0.3 * math.sin(k * 1.9) * (u - 0.5)); y0 = (BH - vh) * 0.5
    return cv2.resize(im[int(y0):int(y0 + vh), int(x0):int(x0 + vw)], (W, H), interpolation=cv2.INTER_LINEAR)


def text_layer(W, H, blocks, shadow=6):
    """blocks: list of (lines, font, color, y_center_or_top, align_center) drawn with soft shadow."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(sh)
    for lines, f, col, y, lh in blocks:
        for i, ln in enumerate(lines):
            x = (W - f.getlength(ln)) / 2; yy = y + i * lh
            sd.text((x + 2, yy + 3), ln, font=f, fill=(0, 0, 0, 255)); d.text((x, yy), ln, font=f, fill=col + (255,))
    return np.asarray(Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(shadow)), im), np.uint8)


def caption(W, H, text, ref, mood, vertical=False):
    m = MOODS[mood]
    sizes = (64, 58, 52, 47, 42, 38) if vertical else (44, 40, 36, 33, 30, 27)
    maxw = W * (0.84 if vertical else 0.78); maxl = 9 if vertical else 5
    for sz in sizes:
        f = lora(sz); lines = wrap(text, f, maxw)
        if len(lines) <= maxl: break
    lh = f.size * 1.42; block = lh * len(lines)
    y0 = (H * 0.56 if vertical else H * 0.5) - block / 2 + 18
    rf = sans(34 if vertical else 20)
    lay = text_layer(W, H, [([ref.upper()], rf, m["accent"], y0 - (90 if vertical else 58), 0),
                            (lines, f, m["text"], y0, lh)])
    a = Image.fromarray(lay); dd = ImageDraw.Draw(a)
    ly = y0 - (40 if vertical else 24)
    dd.line([(W / 2 - 40, ly), (W / 2 + 40, ly)], fill=m["accent"] + (200,), width=2)
    return np.asarray(a, np.uint8)


def over(fr, L, a):
    if a <= 0: return fr
    al = L[..., 3:4].astype(np.float32) / 255 * a
    return fr * (1 - al) + L[..., :3].astype(np.float32) * al


def render(out, audio, caps, duration, images, mood, vertical, intro_lines, outro_lines, brand="SACRED CHANNEL",
           top_hook=None, intro_len=6.0, outro_len=7.0, crf=24, fps=24, maxrate="1400k", cap_pre=0.5, cap_post=0.6):
    W, H = (1080, 1920) if vertical else (1280, 720)
    imgs = [load_img(p, W, H, mood) for p in images]
    vig = vignette(W, H, 0.5 if vertical else 0.55)
    if vertical:  # darker band behind the verse text and the hook, so they stay readable on busy photos
        yy = np.linspace(0, 1, H)[:, None, None]
        band = 1 - 0.42 * np.exp(-((yy - 0.55) / 0.22) ** 2) - 0.30 * np.exp(-((yy - 0.13) / 0.08) ** 2)
        vig = (vig * band).astype(np.float32)
    # scene segments: change photo every ~70s (long) / ~12s (short), at verse boundaries
    seg_len = 14.0 if vertical else 70.0
    segs, cur = [], 0.0
    bounds = [c["a"] for c in caps] + [duration]
    nxt = seg_len
    starts = [0.0]
    for b in bounds:
        if b >= nxt and duration - b > seg_len * 0.4:
            starts.append(b - 0.4); nxt = b + seg_len
    for i, s in enumerate(starts):
        segs.append(dict(img=i % len(imgs), a=s, e=starts[i + 1] if i + 1 < len(starts) else duration))
    m = MOODS[mood]
    layers = [caption(W, H, c["text"], c["ref"], mood, vertical) for c in caps]
    if vertical:
        intro = text_layer(W, H, [(wrap(intro_lines[0][0], sans(70), W * 0.84), sans(70), (255, 255, 255), H * 0.36, 92),
                                  ([intro_lines[1][0]], lora(38), m["accent"], H * 0.36 + 230, 0)])
        outro = text_layer(W, H, [(wrap(outro_lines[0][0], sans(58), W * 0.82), sans(58), (255, 255, 255), H * 0.40, 70),
                                  ([outro_lines[1][0]], sans(44), m["accent"], H * 0.62, 0)])
        hook = text_layer(W, H, [(wrap(top_hook, sans(68), W * 0.86), sans(68), (255, 255, 255), H * 0.10, 86)]) if top_hook else None
    else:
        intro = text_layer(W, H, [(wrap(intro_lines[0][0], sans(54), W * 0.86), sans(54), (255, 255, 255), H * 0.36, 70),
                                  ([intro_lines[1][0]], lora(26), m["accent"], H * 0.36 + 150, 0)])
        outro = text_layer(W, H, [(wrap(outro_lines[0][0], lora(30), W * 0.8), lora(30), (255, 255, 255), H * 0.40, 44),
                                  ([outro_lines[1][0]], sans(30), m["accent"], H * 0.60, 0)])
        hook = None
    bimg = Image.new("RGBA", (W, H), (0, 0, 0, 0)); bd = ImageDraw.Draw(bimg)
    bf = sans(26 if vertical else 16)
    bd.text((W - (40 if vertical else 30) - bf.getlength(brand), H - (120 if vertical else 38)), brand, font=bf, fill=m["accent"] + (150,))
    blay = np.asarray(bimg, np.uint8)

    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(fps), "-i", "-", "-i", audio, "-map", "0:v", "-map", "1:a",
                           "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-maxrate", maxrate, "-bufsize", "4000k",
                           "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    XF = 1.6 if not vertical else 1.0
    n_frames = int(duration * fps)
    for n in range(n_frames):
        t = n / fps
        k = max(i for i, s in enumerate(segs) if s["a"] <= t)
        s = segs[k]; u = (t - s["a"]) / max(1, s["e"] - s["a"])
        fr = view(imgs[s["img"]], W, H, u, k)
        if k > 0 and t - s["a"] < XF:
            p = segs[k - 1]; a = (t - s["a"]) / XF; a = a * a * (3 - 2 * a)
            fr = view(imgs[p["img"]], W, H, (t - p["a"]) / max(1, p["e"] - p["a"]), k - 1) * (1 - a) + fr * a
        fr = fr * vig * min(1, t / 1.5, (duration - t) / 2.0)
        if t < intro_len: fr = over(fr, intro, max(0, min(1, (t - 0.3) / 0.6, (intro_len - 0.3 - t) / 0.7)))
        if t > duration - outro_len: fr = over(fr, outro, max(0, min(1, (t - (duration - outro_len + 0.5)) / 0.8)))
        if hook is not None and t >= intro_len - 0.3: fr = over(fr, hook, min(1, (t - intro_len + 0.3) / 0.5) * (1 if t < duration - outro_len else 0.0))
        for c, L in zip(caps, layers):
            if c["a"] - cap_pre <= t <= c["e"] + cap_post:
                fr = over(fr, L, max(0, min(1, (t - c["a"] + cap_pre) / (cap_pre + 0.2), (c["e"] + cap_post - t) / cap_post)))
        fr = over(fr, blay, 1.0)
        ff.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
    ff.stdin.close(); ff.wait()
    if ff.returncode: raise RuntimeError("ffmpeg failed")


def thumbnail(out, image, mood, big, small, badge=None, vertical=False):
    W, H = (1080, 1920) if vertical else (1280, 720)
    m = MOODS[mood]
    im = load_img(image, W, H, mood, sc=1.0) * (1.25 if mood == "morning" else 1.35)
    im = np.clip(im * vignette(W, H, 0.7), 0, 255).astype(np.uint8)
    base = Image.fromarray(im).convert("RGBA")
    # dark band behind text on the left two thirds
    grad = np.zeros((H, W, 4), np.uint8); xs = np.linspace(1, 0, W)
    grad[..., 3] = (np.clip(xs * 1.4, 0, 1) * 170).astype(np.uint8)[None, :]
    base = Image.alpha_composite(base, Image.fromarray(grad))
    d = ImageDraw.Draw(base)
    fb = sans(84)
    lines = wrap(big.upper(), fb, W * 0.62)
    while len(lines) > 3 and fb.size > 50:
        fb = sans(fb.size - 6); lines = wrap(big.upper(), fb, W * 0.62)
    y = H * 0.5 - len(lines) * fb.size * 1.1 / 2 - 20
    for i, ln in enumerate(lines):
        col = m["accent"] if i == len(lines) - 1 else (255, 255, 255)
        d.text((64 + 4, y + 5), ln, font=fb, fill=(0, 0, 0, 200)); d.text((64, y), ln, font=fb, fill=col + (255,)); y += fb.size * 1.1
    fs = lora(34, "SemiBold"); d.text((66, y + 18), small, font=fs, fill=(240, 236, 226, 255))
    if badge:
        bfnt = sans(26); bw = bfnt.getlength(badge) + 36
        d.rounded_rectangle([64, 48, 64 + bw, 98], radius=24, fill=m["accent"] + (235,))
        d.text((82, 58), badge, font=bfnt, fill=(30, 24, 14, 255))
    base.convert("RGB").save(out, quality=90)
