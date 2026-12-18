#!/usr/bin/env python3
"""Gus-Burton-style edit of a talking-head clip.

Measured from his top reels: jump cut on every phrase, alternating punch-in zooms,
bold all-caps phrase captions (red highlight on key words), emphasis lines slowed
and deepened with a silent beat before them, then a ~0.33s-per-cut montage ending
(his tails run ~180 BPM) that is a placeholder for the song drop.

usage: build.py NAME SOURCE.mp4 [--slow "regex" ...]  (writes out/NAME.mp4)
"""
import sys, os, re, json, random, subprocess, glob, shutil, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
RED = '&H3D3AEB&'            # (235,58,61) in ASS BGR
BEAT = 0.34                  # seconds per montage cut (Gus reel #1: 0.325s)
ZOOMS = [1.0, 1.2, 1.08, 1.28]
SLOW = 0.82
PRE_SILENCE = 0.45
KEY = {'porsche', '911', 'wife', 'engagement', 'ring', 'embarrassed', 'lazy', 'hundred', 'owe',
       'stupid', 'broke', 'day', 'one', '2027', 'five', 'grand', 'sales', 'hate', 'beautiful',
       'amazing', 'hundred', 'thousand', 'trial', 'reels', 'comment', 'auto', 'embarrassing'}
FILLER = {'um', 'uh', 'um,', 'uh,', 'hmm'}


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit('FFMPEG FAIL: ' + ' '.join(cmd)[:300] + '\n' + r.stderr[-800:])


def load_words(path):
    ws = json.load(open(path))
    out = []
    i = 0
    while i < len(ws):
        w, s = ws[i]['w'], ws[i]['s']
        lw = w.lower()
        if lw in FILLER:
            i += 1; continue
        if lw.startswith('portion') and i + 2 < len(ws) and ws[i + 1]['w'] == 'at' and ws[i + 2]['w'].startswith('11'):
            out.append({'w': 'Porsche', 's': s}); out.append({'w': '911' + re.sub(r'[0-9]', '', ws[i + 2]['w']), 's': ws[i + 1]['s']}); i += 3; continue
        w = w.replace('9-11', '911').replace('Tri-Reels', 'trial reels').replace('Finnegan', 'Finnigan').replace('month-at', 'month at')
        out.append({'w': w, 's': s}); i += 1
    for k, x in enumerate(out):
        nxt = out[k + 1]['s'] if k + 1 < len(out) else x['s'] + 1
        x['e'] = min(nxt - 0.02, x['s'] + 0.18 + 0.055 * len(x['w']))
    return out


def phrases(words):
    ph, cur = [], []
    for k, w in enumerate(words):
        cur.append(w)
        nxt = words[k + 1] if k + 1 < len(words) else None
        end_p = w['w'][-1] in '.?!' or (w['w'][-1] == ',' and cur[-1]['e'] - cur[0]['s'] > 2.2)
        if nxt is None or nxt['s'] - w['e'] > 0.28 or end_p or w['e'] - cur[0]['s'] > 3.4:
            ph.append(cur); cur = []
    return ph


def chunks(ph):
    out, cur = [], []
    for w in ph:
        if cur and len(' '.join(x['w'] for x in cur + [w])) > 16:
            out.append(cur); cur = []
        cur.append(w)
        if len(cur) >= 3 or w['w'][-1] in ',.?!':
            out.append(cur); cur = []
    if cur: out.append(cur)
    return out


def ass_time(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f'{h}:{m:02d}:{s:05.2f}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('name'); ap.add_argument('src')
    ap.add_argument('--slow', action='append', default=[])
    ap.add_argument('--montage', type=int, default=11)
    a = ap.parse_args()
    tmp = f'/tmp/claude-0/s/581671322103/scratchpad/work_{a.name}'
    shutil.rmtree(tmp, ignore_errors=True); os.makedirs(tmp)
    words = load_words(f'{HERE}/src/{a.name}.words.json')
    ph = phrases(words)
    def mk(p, slow=False):
        return {'s': p[0]['s'] - 0.10, 'e': p[-1]['e'] + 0.14, 'words': p, 'text': ' '.join(w['w'] for w in p), 'slow': slow}
    parts, nslow = [], 0
    for p in ph:
        text = ' '.join(w['w'] for w in p)
        hit = None
        if nslow < 2:
            for r in a.slow:
                m = re.search(r, text, re.I)
                if m: hit = m; break
        if hit:
            pos, lo, hi = 0, None, None
            for k, w in enumerate(p):
                if pos <= hit.start() < pos + len(w['w']) + 1 and lo is None: lo = k
                if pos < hit.end() <= pos + len(w['w']) + 1: hi = k
                pos += len(w['w']) + 1
            lo = lo or 0; hi = hi if hi is not None else len(p) - 1
            if hi - lo < 1: lo = max(0, lo - 1)
            for sub, sl in ((p[:lo], False), (p[lo:hi + 1], True), (p[hi + 1:], False)):
                if sub: parts.append(mk(sub, sl))
            nslow += 1
        else:
            parts.append(mk(p))
    segs = []
    for sg in parts:
        if segs and sg['s'] < segs[-1]['e']:
            mid = (segs[-1]['e'] + sg['s']) / 2; segs[-1]['e'] = mid; sg['s'] = mid
        sg['s'] = max(0, sg['s']); segs.append(sg)
    # ---- render segments
    clips, events, t_out = [], [], 0.0
    dur_src = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', a.src], capture_output=True, text=True).stdout)
    for i, sg in enumerate(segs):
        z = ZOOMS[i % len(ZOOMS)]
        cw, ch = int(720 / z) // 2 * 2, int(1280 / z) // 2 * 2
        x, y = (720 - cw) // 2, int((1280 - ch) * 0.22)
        d = min(sg['e'], dur_src) - sg['s']
        vf = f'crop={cw}:{ch}:{x}:{y},scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1'
        af = 'aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.015,afade=t=out:st=%.3f:d=0.02' % max(0, d - 0.02)
        speed = 1.0
        if sg['slow']:
            speed = SLOW
            vf += f',setpts=PTS/{SLOW}'
            af = f'aresample=48000,aformat=channel_layouts=stereo,asetrate={int(48000 * SLOW)},aresample=48000,volume=1.1'
        f = f'{tmp}/s{i:03d}.mp4'
        run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{sg["s"]:.3f}', '-t', f'{d:.3f}', '-i', a.src, '-vf', vf, '-af', af,
             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-c:a', 'aac', '-ar', '48000', '-ac', '2', f])
        if sg['slow']:   # silent freeze beat before the slowed line
            fz = f'{tmp}/f{i:03d}.mp4'
            run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                 '-vf', f'select=eq(n\\,0),loop=loop={int(PRE_SILENCE * FPS)}:size=1,trim=duration={PRE_SILENCE},setpts=PTS-STARTPTS,scale=iw*1.04:ih*1.04,crop={W}:{H}',
                 '-map', '0:v', '-map', '1:a', '-t', f'{PRE_SILENCE}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p',
                 '-r', str(FPS), '-c:a', 'aac', '-ar', '48000', '-shortest', fz])
            clips.append(fz); t_out += PRE_SILENCE
        out_dur = d / speed
        # caption events (output-time)
        for ch_ in chunks(sg['words']):
            cs = t_out + (ch_[0]['s'] - sg['s']) / speed
            idx = sg['words'].index(ch_[-1])
            ce_src = sg['words'][idx + 1]['s'] if idx + 1 < len(sg['words']) else ch_[-1]['e'] + 0.12
            ce = t_out + (min(ce_src, sg['e']) - sg['s']) / speed
            parts = []
            for w in ch_:
                tok = w['w'].strip(',.?!').lower()
                txt = re.sub(r'[,.]$', '', w['w']).upper()
                parts.append(('{\\c' + RED + '}' + txt + '{\\c&HFFFFFF&}') if tok in KEY else txt)
            events.append((max(0, cs), ce, ' '.join(parts)))
        clips.append(f); t_out += out_dur
    talk_end = t_out
    # ---- beat-drop montage
    drop_t = None
    foot = sorted(glob.glob(f'{HERE}/footage/*'))
    # silent pre-drop beat: freeze last frame, slight push-in
    fz = f'{tmp}/predrop.mp4'
    last = clips[-1]
    run(['ffmpeg', '-v', 'error', '-y', '-sseof', '-0.1', '-i', last, '-frames:v', '1', f'{tmp}/last.png'])
    run(['ffmpeg', '-v', 'error', '-y', '-loop', '1', '-i', f'{tmp}/last.png', '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-t', '0.9',
         '-vf', f"zoompan=z='1+0.0016*on':d=1:s={W}x{H}:fps={FPS},format=yuv420p", '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', str(FPS),
         '-c:a', 'aac', '-ar', '48000', '-shortest', fz])
    clips.append(fz); t_out += 0.9; drop_t = t_out
    random.seed(7)
    pool = [s for s in segs if s['e'] - s['s'] > 0.5]
    for j in range(a.montage):
        f = f'{tmp}/m{j:02d}.mp4'
        flash = 'eq=brightness=0.35:saturation=1.6:enable=lt(t\\,0.07)'
        if foot:
            fp = foot[j % len(foot)]
            is_img = fp.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.heic'))
            vf = (f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,{flash},fps={FPS},format=yuv420p')
            inp = ['-loop', '1', '-i', fp] if is_img else ['-i', fp]
        else:
            sg = pool[(j * 3 + 1) % len(pool)]
            tt = sg['s'] + random.random() * max(0.05, (sg['e'] - sg['s']) - BEAT)
            z = random.choice([1.0, 1.25, 1.5, 1.8])
            cw, ch = int(720 / z) // 2 * 2, int(1280 / z) // 2 * 2
            x, y = (720 - cw) // 2, int((1280 - ch) * 0.18)
            vf = f'crop={cw}:{ch}:{x}:{y},scale={W}:{H}:flags=lanczos,setsar=1,{flash},fps={FPS},format=yuv420p'
            inp = ['-ss', f'{tt:.3f}', '-i', a.src]
        run(['ffmpeg', '-v', 'error', '-y'] + inp + ['-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo', '-t', f'{BEAT:.3f}', '-vf', vf,
             '-map', '0:v', '-map', '1:a', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-r', str(FPS), '-c:a', 'aac', '-ar', '48000', '-shortest', f])
        clips.append(f); t_out += BEAT
    # ---- concat + captions
    lst = f'{tmp}/list.txt'
    open(lst, 'w').write(''.join(f"file '{c}'\n" for c in clips))
    cat = f'{tmp}/cat.mp4'
    run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', cat])
    ass = f'{tmp}/cap.ass'
    with open(ass, 'w') as fh:
        fh.write(f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Cap,Inter Black,92,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,8,0,2,60,60,560,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
""")
        for s, e, t in events:
            fh.write(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Cap,,0,0,0,,{{\\fscx82\\fscy82\\t(0,90,\\fscx100\\fscy100)}}{t}\n")
    os.makedirs(f'{HERE}/out', exist_ok=True)
    outp = f'{HERE}/out/{a.name}.mp4'
    run(['ffmpeg', '-v', 'error', '-y', '-i', cat, '-vf', f"ass={ass}:fontsdir=/usr/share/fonts", '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
         '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-level', '4.1', '-movflags', '+faststart',
         '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', outp])
    meta = {'name': a.name, 'duration': round(t_out, 2), 'talk_end': round(talk_end, 2), 'drop_at': round(drop_t, 2), 'beat': BEAT,
            'montage_cuts': [round(drop_t + j * BEAT, 2) for j in range(a.montage)], 'slowed': [s['text'] for s in segs if s['slow']], 'phrases': len(segs)}
    json.dump(meta, open(f'{HERE}/out/{a.name}.meta.json', 'w'), indent=1)
    print(json.dumps(meta))


if __name__ == '__main__':
    main()
