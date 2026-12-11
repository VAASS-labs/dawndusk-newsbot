"""Draw the swipeable carousel: cover slide, one slide per story, closing slide.

1080x1350 (4:5) is the size that takes up the most screen on both Instagram
and Facebook feeds. Each story slide uses its photo full-screen with a dark
fade so the text stays readable; without a photo it uses a designed globe
background in the time-of-day colours.
"""
import os
import math
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
F_BOLD = os.path.join(HERE, "fonts", "DejaVuSans-Bold.ttf")
F_REG = os.path.join(HERE, "fonts", "DejaVuSans.ttf")
F_SERIF = os.path.join(HERE, "fonts", "DejaVuSerif-Bold.ttf")
W, H, PAD = 1080, 1350, 70
WHITE, MUTED = (250, 250, 245), (200, 205, 215)

THEMES = {
    "sunrise": {"top": (120, 62, 88), "bottom": (24, 18, 48), "accent": (255, 150, 120)},
    "morning": {"top": (14, 44, 82), "bottom": (5, 14, 30), "accent": (255, 176, 59)},
    "evening": {"top": (92, 30, 56), "bottom": (20, 10, 30), "accent": (255, 128, 92)},
    "night":   {"top": (22, 28, 78), "bottom": (3, 5, 16), "accent": (125, 165, 255)},
}


def font(path, size):
    return ImageFont.truetype(path, size)


def wrap(d, text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        test = f"{cur} {w}".strip()
        if d.textlength(test, font=f) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def fit_text(d, text, path, sizes, max_w, max_lines):
    for s in sizes:
        f = font(path, s)
        lines = wrap(d, text, f, max_w)
        if len(lines) <= max_lines:
            return f, s, lines
    return f, s, lines[:max_lines]


# ---------- backgrounds ----------

def globe_background(theme, strength=1.0):
    """Gradient plus a dotted globe: looks designed even with no photo."""
    grad = Image.linear_gradient("L").resize((W, H))
    img = Image.composite(Image.new("RGB", (W, H), theme["bottom"]),
                          Image.new("RGB", (W, H), theme["top"]), grad)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy, r = W * 0.72, H * 0.36, 520
    tilt = math.radians(20)
    for lat in range(-80, 81, 8):
        for lon in range(0, 360, 5):
            la, lo = math.radians(lat), math.radians(lon + 15)
            x, y, z = math.cos(la) * math.sin(lo), math.sin(la), math.cos(la) * math.cos(lo)
            y, z = y * math.cos(tilt) - z * math.sin(tilt), y * math.sin(tilt) + z * math.cos(tilt)
            if z <= 0:
                continue
            px, py, a = cx + x * r, cy - y * r, int((25 + 85 * z) * strength)
            rad = 1.5 + 2.2 * z
            d.ellipse([px - rad, py - rad, px + rad, py + rad], fill=theme["accent"] + (a,))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=theme["accent"] + (60,), width=2)
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


_FADE = None


def photo_background(photo):
    """Photo filling the slide, with dark fades top and bottom for readable text."""
    global _FADE
    img = ImageOps.fit(photo, (W, H), Image.LANCZOS, centering=(0.5, 0.4))
    if _FADE is None:
        g = Image.linear_gradient("L")  # 0 at top, 255 at bottom
        bottom = g.point(lambda v: 0 if v < 70 else min(240, int((v - 70) * 1.5))).resize((W, H))
        top = g.transpose(Image.FLIP_TOP_BOTTOM).point(lambda v: 0 if v < 205 else int((v - 205) * 3.2)).resize((W, H))
        _FADE = Image.merge("L", [Image.eval(Image.blend(bottom, top, 0.5), lambda v: min(255, v * 2))])
    return Image.composite(Image.new("RGB", (W, H), (6, 8, 14)), img, _FADE)


# ---------- shared pieces ----------

def header(d, theme, brand, right_text):
    d.text((PAD, 58), brand.upper(), font=font(F_SERIF, 34), fill=WHITE)
    f = font(F_BOLD, 26)
    tw = d.textlength(right_text, font=f)
    d.rounded_rectangle([W - PAD - tw - 36, 52, W - PAD, 100], radius=24, fill=theme["accent"])
    d.text((W - PAD - tw - 18, 62), right_text, font=f, fill=(15, 15, 20))


def pill(d, x, y, text, theme):
    f = font(F_BOLD, 24)
    tw = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + tw + 32, y + 44], radius=22, outline=theme["accent"], width=3)
    d.text((x + 16, y + 8), text, font=f, fill=theme["accent"])
    return y + 44


def progress(d, theme, current, total):
    size, gap = 12, 14
    x = (W - (total * size + (total - 1) * gap)) / 2
    for i in range(total):
        fill = theme["accent"] if i == current else (255, 255, 255, 90)
        d.ellipse([x, H - 52, x + size, H - 40], fill=fill if i == current else (110, 115, 125))
        x += size + gap


# ---------- slides ----------

def cover_slide(stories, theme, brand, handle, slot_label, date_label):
    lead = stories[0]
    img = photo_background(lead["photo"]) if lead.get("photo") else globe_background(theme)
    d = ImageDraw.Draw(img)
    header(d, theme, brand, date_label)
    big = font(F_SERIF, 92)
    y = 640
    d.text((PAD, y), slot_label.split()[0].upper(), font=big, fill=WHITE)
    d.text((PAD, y + 100), "BRIEF", font=big, fill=theme["accent"])
    y += 230
    y = pill(d, PAD, y, "TOP STORY", theme) + 22
    f, s, lines = fit_text(d, lead["card_headline"], F_BOLD, (44, 40, 36, 32), W - 2 * PAD, 3)
    for ln in lines:
        d.text((PAD, y), ln, font=f, fill=WHITE)
        y += s + 10
    d.text((PAD, H - 120), f"{len(stories)} stories  ·  Swipe  →", font=font(F_BOLD, 30), fill=theme["accent"])
    d.text((W - PAD - d.textlength(handle, font=font(F_REG, 26)), H - 116), handle, font=font(F_REG, 26), fill=MUTED)
    return img


def story_slide(s, i, total, theme, brand):
    img = photo_background(s["photo"]) if s.get("photo") else globe_background(theme)
    d = ImageDraw.Draw(img)
    header(d, theme, brand, f"{i} / {total}")

    max_w = W - 2 * PAD
    hf, hs, hl = fit_text(d, s["card_headline"], F_BOLD, (58, 52, 48, 44, 40), max_w, 4)
    sf = font(F_REG, 32)
    sl = wrap(d, s["line"], sf, max_w)[:4] if s["line"] else []
    block = 44 + 26 + len(hl) * (hs + 12) + (22 + len(sl) * 44 if sl else 0) + 70
    y = H - 110 - block

    y = pill(d, PAD, y, s.get("topic", "World").upper(), theme) + 26
    for ln in hl:
        d.text((PAD, y), ln, font=hf, fill=WHITE)
        y += hs + 12
    if sl:
        y += 22
        for ln in sl:
            d.text((PAD, y), ln, font=sf, fill=(225, 228, 235))
            y += 44
    y += 24
    d.text((PAD, y), "Source: " + ", ".join(s["sources"][:3]), font=font(F_BOLD, 24), fill=theme["accent"])
    if s.get("photo_credit"):
        credit = "Representative image · " + s["photo_credit"]
        d.text((PAD, H - 88), credit, font=font(F_REG, 20), fill=MUTED)
    progress(d, theme, i, total + 2)
    return img


def end_slide(stories, theme, brand, handle, slot_label, next_time):
    img = globe_background(theme, strength=0.45)
    d = ImageDraw.Draw(img)
    header(d, theme, brand, "Recap")
    y = 190
    d.text((PAD, y), f"That was your", font=font(F_REG, 40), fill=MUTED)
    d.text((PAD, y + 52), slot_label, font=font(F_SERIF, 72), fill=WHITE)
    y += 170
    f = font(F_BOLD, 30)
    for i, s in enumerate(stories, 1):
        lines = wrap(d, s["card_headline"], f, W - 2 * PAD - 60)[:2]
        d.text((PAD, y), str(i), font=font(F_SERIF, 34), fill=theme["accent"])
        for ln in lines:
            d.text((PAD + 60, y), ln, font=f, fill=WHITE)
            y += 40
        y += 22
    y = max(y + 20, H - 400)
    d.rounded_rectangle([PAD, y, W - PAD, y + 190], radius=28, fill=None, outline=theme["accent"], width=3)
    d.text((PAD + 40, y + 30), "Which story matters most to you?", font=font(F_BOLD, 34), fill=WHITE)
    d.text((PAD + 40, y + 80), "Comment its number below", font=font(F_REG, 30), fill=MUTED)
    d.text((PAD + 40, y + 128), f"Next update at {next_time}", font=font(F_BOLD, 30), fill=theme["accent"])
    hf = font(F_BOLD, 38)
    follow = f"Follow {handle}"
    d.text(((W - d.textlength(follow, font=hf)) / 2, H - 130), follow, font=hf, fill=WHITE)
    progress(d, theme, len(stories) + 1, len(stories) + 2)
    return img


def make_slides(stories, slot, slot_label, date_label, brand, handle, next_time, out_dir, stamp):
    theme = THEMES.get(slot, THEMES["morning"])
    slides = [cover_slide(stories, theme, brand, handle, slot_label, date_label)]
    slides += [story_slide(s, i, len(stories), theme, brand) for i, s in enumerate(stories, 1)]
    slides.append(end_slide(stories, theme, brand, handle, slot_label, next_time))
    paths = []
    for n, img in enumerate(slides):
        p = os.path.join(out_dir, f"{stamp}_{n:02d}.jpg")
        img.save(p, "JPEG", quality=90)
        paths.append(p)
    return paths


# ---------- single-image post (default) ----------

def _rounded(img, size, radius):
    """Crop an image to `size` with rounded corners; returns (image, mask)."""
    im = ImageOps.fit(img, size, Image.LANCZOS, centering=(0.5, 0.45))
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=radius, fill=255)
    return im, mask


def _placeholder(theme, size):
    """Tile cut from the dotted globe, used when a story has no photo."""
    g = globe_background(theme, 1.0)
    cx, cy = int(W * 0.72), int(H * 0.36)
    half_w = min(300, W - cx)
    half_h = int(half_w * size[1] / size[0])
    return g.crop((cx - half_w, cy - half_h, cx + half_w, cy + half_h))


def single_card(stories, slot, slot_label, date_label, brand, handle, next_time):
    theme = THEMES.get(slot, THEMES["morning"])
    img = globe_background(theme, 0.35)
    d = ImageDraw.Draw(img)
    header(d, theme, brand, date_label)
    d.text((PAD, 122), slot_label.upper(), font=font(F_SERIF, 56), fill=theme["accent"])

    # Lead story: big photo with the headline on it
    lead = stories[0]
    box = (W - 2 * PAD, 400)
    photo = lead.get("photo") or _placeholder(theme, box)
    ph, mask = _rounded(photo, box, 26)
    fade = Image.linear_gradient("L").point(lambda v: 0 if v < 100 else min(235, int((v - 100) * 1.6))).resize(box)
    ph = Image.composite(Image.new("RGB", box, (6, 8, 14)), ph, fade)
    img.paste(ph, (PAD, 205), mask)
    d = ImageDraw.Draw(img)
    pill_y = 225
    f = font(F_BOLD, 22)
    tag = f"1 · {lead.get('topic', 'World').upper()}"
    tw = d.textlength(tag, font=f)
    d.rounded_rectangle([PAD + 20, pill_y, PAD + 20 + tw + 28, pill_y + 40], radius=20, fill=theme["accent"])
    d.text((PAD + 34, pill_y + 7), tag, font=f, fill=(15, 15, 20))
    hf, hs, hl = fit_text(d, lead["card_headline"], F_BOLD, (40, 36, 33, 30), box[0] - 50, 3)
    y = 205 + box[1] - 30 - 32 - len(hl) * (hs + 8)
    for ln in hl:
        d.text((PAD + 25, y), ln, font=hf, fill=WHITE)
        y += hs + 8
    d.text((PAD + 25, y + 4), "Source: " + ", ".join(lead["sources"][:3]), font=font(F_BOLD, 21), fill=theme["accent"])

    # Other stories: thumbnail + headline rows
    y = 635
    row_h, thumb = 140, (190, 124)
    for i, s in enumerate(stories[1:5], 2):
        photo = s.get("photo") or _placeholder(theme, thumb)
        th, m = _rounded(photo, thumb, 16)
        img.paste(th, (PAD, y), m)
        d = ImageDraw.Draw(img)
        d.text((PAD + 8, y + 4), str(i), font=font(F_SERIF, 34), fill=WHITE, stroke_width=3, stroke_fill=(0, 0, 0))
        tx = PAD + thumb[0] + 26
        rf, rs, rl = fit_text(d, s["card_headline"], F_BOLD, (29, 27, 25, 23), W - PAD - tx, 3)
        ty = y + 4
        for ln in rl:
            d.text((tx, ty), ln, font=rf, fill=WHITE)
            ty += rs + 6
        d.text((tx, ty + 4), s.get("topic", "World").upper() + "  ·  " + ", ".join(s["sources"][:2]),
               font=font(F_BOLD, 19), fill=theme["accent"])
        y += row_h

    # Footer
    d.line([PAD, H - 105, W - PAD, H - 105], fill=(255, 255, 255), width=1)
    d.text((PAD, H - 82), f"Follow {handle}", font=font(F_BOLD, 30), fill=WHITE)
    nt = f"Next update {next_time}"
    nf = font(F_BOLD, 26)
    d.text((W - PAD - d.textlength(nt, font=nf), H - 78), nt, font=nf, fill=theme["accent"])
    if any(s.get("photo_credit") for s in stories[:5]):
        src = "Pixabay" if any("Pixabay" in (x.get("photo_credit") or "") for x in stories[:5]) else "Pexels"
        d.text((PAD, H - 36), f"Representative images from {src}", font=font(F_REG, 17), fill=MUTED)
    return img
