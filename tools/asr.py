import os, sys, json, glob, soundfile as sf, sherpa_onnx
wav,out=sys.argv[1:3]
d=glob.glob(os.environ.get("STT_DIR","/tmp/stt")+"/sherpa-onnx-nemo-parakeet*/")[0]
r=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=d+"encoder.int8.onnx",decoder=d+"decoder.int8.onnx",joiner=d+"joiner.int8.onnx",tokens=d+"tokens.txt",model_type="nemo_transducer",num_threads=4)
a,sr=sf.read(wav,dtype="float32"); s=r.create_stream(); s.accept_waveform(sr,a); r.decode_stream(s)
res=s.result
# merge sub-word tokens into words
words=[];cur=None
for t,ts in zip(res.tokens,res.timestamps):
    if t.startswith(" ") or cur is None:
        if cur: words.append(cur)
        cur={"w":t.strip(),"start":ts}
    else: cur["w"]+=t
if cur: words.append(cur)
for i,w in enumerate(words): w["end"]=words[i+1]["start"] if i+1<len(words) else len(a)/sr
json.dump({"text":res.text,"words":words},open(out,"w"),indent=1)
print(res.text); print([(w["w"],round(w["start"],2)) for w in words])
