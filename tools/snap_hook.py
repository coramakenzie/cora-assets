"""Snapchat-style text-bar hook: python3 -I tools/snap_hook.py hook.mov out.mp4 --text "..." [--y 400]
Overlays a grey/transparent full-width caption bar (white text, Apple emoji at the end) on the hook clip for its
whole duration; output encoded like caption_cta.py output so it can be stream-copy concatenated in front of it."""
import argparse, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "fonts", "Arimo-Medium.ttf")   # Helvetica/Arial-like, matches the sample reel text

def bar_png(text, emoji_png, W, H, y_center=400, size=30.0, pad_x=20, pad_y=0, alpha=153, S=1):
    k = W / 720
    f = ImageFont.truetype(FONT, round(size * k))
    em = round(size * k * 1.05)
    emo = Image.open(emoji_png).convert("RGBA").resize((em, em), Image.LANCZOS)
    maxw = W - 2 * round(pad_x * k)
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if f.getlength(t) + (em + f.getlength(" ") if w == words[-1] else 0) <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w
    lines.append(cur)
    lh = round(size * k * 1.22)
    bh = round(size * k * 2.2) + (len(lines) - 1) * lh   # sample bar is ~2.2x the font size tall for one line
    pad_y = (bh - lh * len(lines)) / 2 / k
    top = round(y_center * k - bh / 2)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([0, top, W, top + bh], fill=(0, 0, 0, alpha))
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        last = i == len(lines) - 1
        tw = f.getlength(ln) + ((f.getlength(" ") + em) if last else 0)
        x = (W - tw) / 2; ty = top + round(pad_y * k) + i * lh
        d.text((x, ty + lh * 0.5), ln, font=f, fill=(255, 255, 255, 255), anchor="lm")
        if last: img.alpha_composite(emo, (round(x + f.getlength(ln) + f.getlength(" ")), round(ty + lh * 0.5 - em / 2)))
    return img

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("inp"); ap.add_argument("out"); ap.add_argument("--text", required=True)
    ap.add_argument("--emoji", default=os.path.join(HERE, "assets", "skull-apple.png")); ap.add_argument("--y", type=float, default=400)
    ap.add_argument("--size", type=float, default=30.0); ap.add_argument("--png-only"); a = ap.parse_args()
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "csv=p=0", a.inp], capture_output=True, text=True).stdout.split()
    W, H = (2160, 3840)
    img = bar_png(a.text.replace(" 💀", "").replace("💀", "").strip(), a.emoji, W, H, a.y, size=a.size)
    p = tempfile.mktemp(suffix=".png"); img.save(p)
    if a.png_only: img.save(a.png_only); return
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.inp, "-i", p, "-filter_complex", "[0:v][1:v]overlay=format=auto,format=yuv420p[v]",
        "-map", "[v]", "-map", "0:a:0", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", "60", "-c:a", "aac", "-b:a", "124k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart", a.out], check=True)
    print("wrote", a.out)
main()
