"""Brief card -> 1080x1920 Reel with motion design and an original ambient soundtrack."""
import sys, subprocess, os, math
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "fonts")
def F(name, size): return ImageFont.truetype(os.path.join(FONTS, name), size)
W, H = 1080, 1920

def pick_track(key):
    """Choose a track from music/ (mp3, m4a, wav, aac, ogg). Rotates by day and slot. None if the folder has none."""
    import glob, datetime, zlib
    files = sorted(sum((glob.glob(os.path.join(HERE, "music", e)) for e in ("*.mp3", "*.m4a", "*.wav", "*.aac", "*.ogg")), []))
    if not files:
        return None
    return files[(datetime.date.today().toordinal() * 4 + zlib.crc32(key.encode())) % len(files)]

def _center(d, y, text, font, fill):
    d.text(((W - d.textlength(text, font=font)) / 2, y), text, font=font, fill=fill)

def build(card_path, out_mp4, label, accent, seconds=15, mood="calm"):
    tmp = out_mp4 + ".tmp"; os.makedirs(tmp, exist_ok=True)
    bg_png, card_png, glow_png, bar_png, wav = [os.path.join(tmp, n) for n in
        ("bg.png", "card.png", "glow.png", "bar.png", "pad.wav")]
    card = Image.open(card_path).convert("RGB")
    # background: blurred, darkened card with a vignette
    bg = card.resize((int(card.width * H / card.height), H))
    bg = bg.crop(((bg.width - W) // 2, 0, (bg.width - W) // 2 + W, H)).filter(ImageFilter.GaussianBlur(50))
    bg = ImageEnhance.Brightness(bg).enhance(0.38)
    vig = Image.new("L", (W, H), 0); ImageDraw.Draw(vig).ellipse((-250, 250, W + 250, H - 250), fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(220))
    bg = Image.composite(bg, Image.new("RGB", (W, H), (0, 0, 0)), vig.point(lambda p: 90 + p * 165 // 255))
    d = ImageDraw.Draw(bg)
    _center(d, 110, "DAWN & DUSK WORLD", F("DejaVuSerif-Bold.ttf", 50), (255, 255, 255))
    d.rectangle((W // 2 - 60, 186, W // 2 + 60, 190), fill=accent)
    _center(d, 212, label.upper(), F("DejaVuSans-Bold.ttf", 36), accent)
    _center(d, 268, "TOP 5 WORLD STORIES", F("DejaVuSans.ttf", 28), (235, 235, 235))
    _center(d, 1690, "Follow @dawndusk.world", F("DejaVuSans-Bold.ttf", 40), (255, 255, 255))
    _center(d, 1752, "6 AM  ·  11 AM  ·  6 PM  ·  11:58 PM IST", F("DejaVuSans.ttf", 29), accent)
    _center(d, 1810, "Share this with someone who should know", F("DejaVuSans.ttf", 26), (215, 215, 215))
    bg.save(bg_png)
    # card with rounded corners and soft shadow baked into an RGBA image
    cw = 1000; ch = int(card.height * cw / card.width)
    c = card.resize((cw, ch), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (cw, ch), 0); ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw, ch), 36, fill=255)
    pad = 60; out = Image.new("RGBA", (cw + 2 * pad, ch + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 14, pad + cw, pad + ch + 14), 36, fill=(0, 0, 0, 170))
    out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(26)))
    out.paste(c, (pad, pad), mask); out.save(card_png)
    # soft accent glow that drifts across the background
    g = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse((100, 100, 800, 800), fill=tuple(accent) + (95,))
    g.filter(ImageFilter.GaussianBlur(150)).save(glow_png)
    # progress bar
    Image.new("RGBA", (W, 12), tuple(accent) + (255,)).save(bar_png)
    # music: a track you put in the repo's music/ folder (rotates through them), else a generated pad
    track = pick_track(os.path.basename(out_mp4))
    if not track:
        from music import make as make_music
        make_music(wav, seconds, mood=mood)
        track = wav
    s = str(seconds)
    vol = os.getenv("MUSIC_VOLUME", "0.28")
    cardw = f"1000*(1+0.045*min(1,max(0,(t-1))/{seconds-1}))"
    fc = (
        # glow drifts left-right behind the card
        f"[0:v][1:v]overlay=x='-100+300*sin(t*0.5)':y='260+420*(0.5+0.5*sin(t*0.35))':format=auto[a];"
        # card eases up from below with fade-in, then slow push-in
        f"[2:v]scale=w='trunc(({cardw}+120)/2)*2':h=-2:eval=frame,format=rgba,fade=t=in:st=0:d=0.7:alpha=1[c];"
        f"[a][c]overlay=x='(W-w)/2':y='(H-h)/2+30+if(lt(t,1.0),260*pow(1-t,3),0)':eval=frame:format=auto[b];"
        # progress bar sweeps across the bottom
        f"[b][3:v]overlay=x='-W+W*t/{s}':y='H-12':eval=frame:format=auto,format=yuv420p[v];"
        f"[4:a]atrim=0:{seconds},asetpts=N/SR/TB,volume={vol},afade=t=in:st=0:d=0.8,afade=t=out:st={seconds-1.5}:d=1.5[a]"
    )
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-loop", "1", "-framerate", "30", "-t", s, "-i", bg_png,
           "-loop", "1", "-framerate", "30", "-t", s, "-i", glow_png,
           "-loop", "1", "-framerate", "30", "-t", s, "-i", card_png,
           "-loop", "1", "-framerate", "30", "-t", s, "-i", bar_png,
           "-stream_loop", "-1", "-i", track, "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-t", s, "-movflags", "+faststart", out_mp4]
    subprocess.run(cmd, check=True)
    for f in os.listdir(tmp): os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    return out_mp4

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], sys.argv[3], tuple(int(x) for x in sys.argv[4].split(",")))
