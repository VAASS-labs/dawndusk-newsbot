"""Turn a 1080x1350 brief card into a 1080x1920 Reel (MP4) with a slow zoom."""
import sys, subprocess, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance
FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
def F(name, size): return ImageFont.truetype(os.path.join(FONTS, name), size)

def build(card_path, out_mp4, label, accent, seconds=15):
    bg_png, card_png = out_mp4 + ".bg.png", out_mp4 + ".card.png"
    card = Image.open(card_path).convert("RGB")
    W, H = 1080, 1920
    bg = card.resize((W, int(card.height * W / card.width * 1.45))).crop((0, 0, W, H)) if False else card.resize((int(card.width * H / card.height), H))
    bg = bg.crop(((bg.width - W) // 2, 0, (bg.width - W) // 2 + W, H)).filter(ImageFilter.GaussianBlur(40))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)
    d = ImageDraw.Draw(bg)
    t1 = "DAWN & DUSK WORLD"
    f1 = F("DejaVuSerif-Bold.ttf", 46)
    d.text(((W - d.textlength(t1, font=f1)) / 2, 120), t1, font=f1, fill=(255, 255, 255))
    t2 = f"{label}  ·  Top 5 world stories"
    f2 = F("DejaVuSans-Bold.ttf", 36)
    d.text(((W - d.textlength(t2, font=f2)) / 2, 190), t2, font=f2, fill=accent)
    t3 = "Follow @dawndusk.world for 4 updates a day"
    f3 = F("DejaVuSans-Bold.ttf", 34)
    d.text(((W - d.textlength(t3, font=f3)) / 2, 1700), t3, font=f3, fill=(255, 255, 255))
    t4 = "6 AM  ·  11 AM  ·  6 PM  ·  11:58 PM IST"
    f4 = F("DejaVuSans.ttf", 30)
    d.text(((W - d.textlength(t4, font=f4)) / 2, 1760), t4, font=f4, fill=accent)
    bg.save(bg_png)
    card.save(card_png)
    # card: fades/zooms in during first second, then slow push-in
    vf = (
        "[1:v]scale=w='trunc(1000*(if(lt(t,1),0.92+0.08*t,1+0.05*(t-1)/" + str(seconds - 1) + "))/2)*2':h=-2:eval=frame,"
        "format=rgba,fade=t=in:st=0:d=0.8:alpha=1[c];"
        "[0:v][c]overlay=x='(W-w)/2':y='(H-h)/2+20':eval=frame:format=auto,format=yuv420p[v]"
    )
    cmd = ["ffmpeg", "-y", "-loglevel", "error",
           "-loop", "1", "-framerate", "30", "-t", str(seconds), "-i", bg_png,
           "-loop", "1", "-framerate", "30", "-t", str(seconds), "-i", card_png,
           "-f", "lavfi", "-t", str(seconds), "-i", "anullsrc=r=44100:cl=stereo",
           "-filter_complex", vf, "-map", "[v]", "-map", "2:a",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", out_mp4]
    subprocess.run(cmd, check=True)
    for f in (bg_png, card_png):
        os.remove(f)
    return out_mp4

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2], sys.argv[3], tuple(int(x) for x in sys.argv[4].split(",")))
