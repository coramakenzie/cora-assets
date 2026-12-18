import sys, json, subprocess, numpy as np, sherpa_onnx
M = '/tmp/claude-0/s/581671322103/scratchpad/model/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8'
rec = sherpa_onnx.OfflineRecognizer.from_transducer(
    encoder=f'{M}/encoder.int8.onnx', decoder=f'{M}/decoder.int8.onnx', joiner=f'{M}/joiner.int8.onnx',
    tokens=f'{M}/tokens.txt', model_type='nemo_transducer', num_threads=4)
for src in sys.argv[1:]:
    raw = subprocess.run(['ffmpeg','-v','error','-i',src,'-ac','1','-ar','16000','-f','f32le','-'],capture_output=True).stdout
    x = np.frombuffer(raw, dtype=np.float32)
    # chunk into <=30s pieces at silence-ish boundaries is unnecessary for parakeet; do 25s chunks
    words = []
    step = 16000*25
    for off in range(0, len(x), step):
        s = rec.create_stream(); s.accept_waveform(16000, x[off:off+step]); rec.decode_stream(s)
        r = s.result; toks, ts = r.tokens, r.timestamps
        cur, st = '', None
        for t, tm in zip(toks, ts):
            if t.startswith(' ') or cur == '':
                if cur: words.append({'w': cur.strip(), 's': round(st + off/16000, 2)})
                cur, st = t, tm
            else: cur += t
        if cur: words.append({'w': cur.strip(), 's': round(st + off/16000, 2)})
    out = src.split('/')[-1].split('-')[-1].replace('.mp4','')
    json.dump(words, open(f'src/{out}.words.json','w'))
    print(out, len(words), 'words |', ' '.join(w['w'] for w in words)[:600], flush=True)
