#!/usr/bin/env python3
"""Add Steve-10-style captions + red 'GoFundMe linked in bio' CTA to a vertical video.
usage: caption_cta.py in.mov out.mp4 [--cta "GoFundMe linked in bio"] [--words words.json]
Nothing else about the video is altered (resolution/fps kept; audio copied)."""
import sys, os, re, json, glob, subprocess, tempfile, argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFont

STT = os.environ.get("STT_DIR", "/tmp/stt"); HERE = os.path.dirname(os.path.abspath(__file__))
HERE_FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
# TikTok Sans 36pt Medium == CapCut "Classic" / TikTok "Display Medium" (open source, OFL). Verified from the FinFuel chat:
# font "display", size 77 @1080w, squeeze 0.81 (horizontal), white, NO shadow, thin dark outline when the reference has one.
CAP_FONT = os.path.join(HERE_FONTS, "TikTokSans-Display-Medium.ttf")
CTA_FONT = os.path.join(HERE_FONTS, "TikTokSans-Display-SemiBold.ttf")
SQUEEZE = 1.0   # Steve 10 measured: no squeeze at this size (FinFuel used 0.81 at size 77)
EMOJI = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
CENSOR = {"died": "d*ed", "dead": "d*ad", "die": "d*e", "dies": "d*es", "death": "d*ath", "killed": "k*lled", "kill": "k*ll",
          "suicide": "su*cide", "passed away": "passed away", "cancer": "cancer"}
CENSOR.pop("passed away"); CENSOR.pop("cancer")
MAXLINE, MAXCHUNK = 25, 50
CONJ = {"and", "but", "or", "so", "to", "that", "because", "then", "if"}

def run(c, **k): return subprocess.run(c, check=True, **k)

def probe(path):
    o = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,r_frame_rate:stream_side_data=rotation", "-of", "json", path]))["streams"][0]
    w, h = o["width"], o["height"]
    rot = 0
    for sd in o.get("side_data_list", []):
        rot = int(sd.get("rotation", 0))
    if abs(rot) in (90, 270): w, h = h, w
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))
    return w, h, dur

def transcribe(path, out):
    wav = out + ".wav"
    run(["ffmpeg", "-v", "error", "-y", "-i", path, "-ac", "1", "-ar", "16000", wav])
    run([sys.executable, "-I", HERE + "/asr.py", wav, out], stdout=subprocess.DEVNULL)
    return json.load(open(out))["words"]

def cens(w):
    m = re.match(r"^(\W*)(.*?)(\W*)$", w)
    core = m.group(2); rep = CENSOR.get(core.lower())
    if rep:
        if core[0].isupper(): rep = rep[0].upper() + rep[1:]
        return m.group(1) + rep + m.group(3)
    return w

def chunk(words):
    # sentence-ish groups, then split long ones near a conjunction / middle
    sents, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.!?]$", w["w"]): sents.append(cur); cur = []
    if cur: sents.append(cur)
    out = []
    def length(ws): return len(" ".join(x["w"] for x in ws))
    def split(ws):
        if length(ws) <= MAXCHUNK and not (length(ws) > 30 and any(re.search(r"[,;]$", x["w"]) for x in ws[3:-3])): return [ws]
        best, bs = None, 1e9
        for i in range(2, len(ws) - 1):
            a, b = ws[:i], ws[i:]
            pen = abs(length(a) - length(b))
            if re.search(r"[,;:]$", ws[i-1]["w"]): pen -= 12
            if ws[i]["w"].lower().strip(",.") in CONJ: pen -= 16
            if ws[i-1]["w"].lower() in {"a", "the", "to", "of", "his", "her", "and"}: pen += 15
            if pen < bs: best, bs = i, pen
        return split(ws[:best]) + split(ws[best:])
    for s in sents: out += split(s)
    merged = []  # merge a short clause with the next one if they fit together (e.g. 'that would be awesome' + 'and please pray for Steve')
    for c in out:
        pe = merged[-1][-1]["w"] if merged else ""
        # never glue two sentences together unless the first is a tiny '.' fragment like 'No.'; never merge after '?' or '!'
        cross_ok = (not re.search(r"[.?!]$", pe)) or (re.search(r"\.$", pe) and len(merged[-1]) <= 2 and merged[-1][-1]["end"] - merged[-1][0]["start"] <= 0.9)
        if merged and cross_ok and length(merged[-1]) < 24 and length(merged[-1]) + 1 + length(c) <= MAXCHUNK:
            if c[0]["w"].lower() in CONJ | {"and"}: c[0] = dict(c[0], w=c[0]["w"].lower())
            merged[-1] = merged[-1] + c
        else: merged.append(c)
    return merged

def wrap(text):
    if len(text) <= MAXLINE: return [text]
    ws = text.split(); best, bs = 1, 1e9
    for i in range(1, len(ws)):
        a, b = " ".join(ws[:i]), " ".join(ws[i:]); s = abs(len(a) - len(b)) + max(0, max(len(a), len(b)) - 30) * 3
        if s < bs: best, bs = i, s
    return [" ".join(ws[:best]), " ".join(ws[best:])]

def wrap_n(text, n=3):
    """balanced split into n lines (for the optional top text)"""
    import itertools
    ws = text.split(); best, bs = None, 1e9
    for cuts in itertools.combinations(range(1, len(ws)), n - 1):
        parts = [" ".join(ws[a:b]) for a, b in zip((0,) + cuts, cuts + (len(ws),))]
        sc = max(map(len, parts))
        if sc < bs: best, bs = parts, sc
    return best

def render_caption(lines, W, H, S, size=40.6, stroke=3.4, track=0.2, pitch=48.6, dy=0.0, top0=None):
    """CapCut Classic captions fitted to the Steve 10 sample (word boxes match within ~1px at 720w):
    TikTok Sans Display Medium, white, outline ~3px, 0.2px tracking, kerning kept."""
    f = ImageFont.truetype(CAP_FONT, size * S)
    asc = -f.getbbox("d", anchor="ls")[1]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        top = (top0 + pitch * i) * S if top0 is not None else (903 + dy + pitch * i) * S if len(lines) == 2 else (927 + dy) * S   # measured ink tops in the sample (720w)
        base = top + asc
        adv = [f.getlength(c) for c in ln]   # plain per-letter advances, NO kerning (matches the viral original; measured gaps d*ed)
        xs = [sum(adv[:k]) + k * track * S for k in range(len(ln))]
        total = sum(adv) + len(ln) * track * S
        x0 = W / 2 - total / 2
        sw = max(1, round(stroke * S))
        for ch, x in zip(ln, xs):   # pass 1: every outline, so a later letter's outline never covers an earlier white letter
            if ch != " ":
                d.text((x0 + x, base), ch, font=f, fill=(0, 0, 0, 255), anchor="ls", stroke_width=sw, stroke_fill=(0, 0, 0, 255))
        for ch, x in zip(ln, xs):   # pass 2: white fills on top
            if ch != " ":
                d.text((x0 + x, base), ch, font=f, fill=(255, 255, 255, 255), anchor="ls")
    return img

def last_cut(path, dur):
    """pts_time of the first frame of the LAST clip (last hard cut); the CTA must appear on exactly that frame."""
    o = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-vf", "scale=320:-2,select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    ts = [float(m) for m in re.findall(r"pts_time:([0-9.]+)", o)]
    ts = [t for t in ts if 0.5 < t < dur - 0.3]
    return ts[-1] if ts else None

def render_cta(text, W, H, S, y0n=774, color=(235, 58, 61)):
    f = ImageFont.truetype(CTA_FONT, 36 * S)
    f = ImageFont.truetype(CTA_FONT, 36 * S * (426 * S) / f.getlength("GoFundMe linked in bio"))
    tw = f.getlength(text); pad = 22 * S; emw = 40 * S
    pw = round(pad + tw + 8 * S + emw + 14 * S); ph = round(58 * S)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    x0 = round((W - pw) / 2); y0 = round(y0n * S)
    d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=round(7 * S), fill=tuple(color) + (255,))
    d.text((x0 + pad, y0 + ph / 2 + 1.5 * S), text, font=f, fill=(255, 255, 255, 255), anchor="lm")
    e = Image.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "pray-medium-light-apple.png")).convert("RGBA")  # Apple 🙏🏼
    eh = round(40 * S); e = e.resize((eh, eh), Image.LANCZOS)
    img.alpha_composite(e, (round(x0 + pad + tw + 8 * S), round(y0 + (ph - eh) / 2)))
    return img

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--cta", default="GoFundMe linked in bio"); ap.add_argument("--no-cta", action="store_true"); ap.add_argument("--cta-color", default="235,58,61", help="pill background R,G,B"); ap.add_argument("--top-text"); ap.add_argument("--top-text-end", type=float, default=4.0); ap.add_argument("--top-text-y", type=float, default=215.0, help="ink top of the first line (720w px)"); ap.add_argument("--top-text-lines", type=int, default=3); ap.add_argument("--words")
    ap.add_argument("--cta-dur", type=float, default=1.6); ap.add_argument("--cta-start", type=float); ap.add_argument("--cta-y", type=float, default=774.0, help="top of the CTA pill, px at 720w"); ap.add_argument("--dy-at", nargs="*", default=[], help="per-caption vertical shift as INDEX:DY (px at 720w), e.g. 0:199 moves only the first caption down"); ap.add_argument("--dy-until", nargs="*", default=[], help="INDEX:DY:T  caption INDEX is shifted by DY (px at 720w) only until time T (the cut), then returns to its normal height"); ap.add_argument("--skip", type=int, default=0, help="do not caption the first N captions (raw intro with no text)"); ap.add_argument("--join", type=int, nargs="*", default=[], help="0-based caption indices to merge with the next caption"); ap.add_argument("--cap-dy", type=float, default=0.0, help="shift captions vertically, px at 720w (negative = up)"); a = ap.parse_args()
    W, H, dur = probe(a.inp); S = W / 720
    tmp = tempfile.mkdtemp(dir=os.environ.get("TMPDIR", "/tmp"))
    words = json.load(open(a.words))["words"] if a.words else transcribe(a.inp, tmp + "/w.json")
    chunks = chunk(words)
    for j in sorted(a.join, reverse=True): chunks[j:j + 2] = [chunks[j] + chunks[j + 1]]
    caps = []
    for i, c in enumerate(chunks):
        st = c[0]["start"]; en = chunks[i + 1][0]["start"] if i + 1 < len(chunks) else dur
        if en - c[-1]["end"] > 0.5 or en - st > 4: en = min(en, c[-1]["end"] + 0.35)
        if i + 1 == len(chunks): en = dur
        txt = " ".join(cens(x["w"]) for x in c); txt = re.sub(r"[,.]+(?=\s)|[,.]+$", "", txt)  # reference drops trailing punctuation
        caps.append((0.0 if i == 0 and a.skip == 0 else max(0, st), en, wrap(txt)))   # first caption is on from the very first frame
    caps = caps[a.skip:]
    for c in caps: print(f"{c[0]:6.2f}-{c[1]:6.2f}  {' / '.join(c[2])}")
    du = {int(x.split(':')[0]) - a.skip: (float(x.split(':')[1]), float(x.split(':')[2])) for x in a.dy_until}
    ncaps = []
    for i, (st, en, ls) in enumerate(caps):
        if i in du and st < du[i][1] < en: ncaps += [(st, du[i][1], ls, i, du[i][0]), (du[i][1], en, ls, i, 0.0)]
        else: ncaps.append((st, en, ls, i, None))
    caps = ncaps
    dyat = {int(x.split(':')[0]) - a.skip: float(x.split(':')[1]) for x in a.dy_at}   # indices refer to the original caption numbering
    ins, fl, last = ["-i", a.inp], [], "0:v"
    n = 1
    for k, (st, en, ls, i, dyx) in enumerate(caps):
        p = f"{tmp}/c{k}.png"; render_caption(ls, W, H, S, dy=a.cap_dy + (dyx if dyx is not None else dyat.get(i, 0.0))).save(p); ins += ["-i", p]
        fl.append(f"[{last}][{n}:v]overlay=enable='between(t,{st:.3f},{en:.3f})':format=auto[v{n}]"); last = f"v{n}"; n += 1
    if a.top_text:
        p = f"{tmp}/top.png"; render_caption(wrap_n(a.top_text, a.top_text_lines), W, H, S, top0=a.top_text_y).save(p); ins += ["-i", p]
        lbl = "vtop" if not a.no_cta else "vout"
        fl.append(f"[{last}][{n}:v]overlay=enable='between(t,0,{a.top_text_end:.3f})':format=auto[{lbl}]"); last = lbl; n += 1
    if a.no_cta:
        if last != "vout": fl.append(f"[{last}]null[vout]")
    else:
        p = f"{tmp}/cta.png"; render_cta(a.cta, W, H, S, a.cta_y, tuple(int(x) for x in a.cta_color.split(','))).save(p); ins += ["-i", p]
        lc = a.cta_start if a.cta_start is not None else last_cut(a.inp, dur)
        cs = max(0, dur - a.cta_dur) if lc is None else lc - 0.0005   # CTA starts on the very frame the last clip starts
        print(f"last clip starts {lc}; CTA from {cs:.4f}")
        fl.append(f"[{last}][{n}:v]overlay=enable='gte(t,{cs:.3f})':format=auto[vout]")
    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fl), "-map", "[vout]", "-map", "0:a?",
         "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", a.out])
    print("wrote", a.out)
main()
