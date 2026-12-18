#!/bin/bash
# One-time speech-to-text setup (needs github.com + pypi access). Model: NVIDIA Parakeet TDT 0.6B v2 via sherpa-onnx (word timestamps).
set -e; D=${STT_DIR:-/tmp/stt}; mkdir -p $D; cd $D
pip install -q sherpa-onnx numpy soundfile pillow
M=sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8
[ -d $M ] || { curl -sL -o $M.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/$M.tar.bz2; tar xjf $M.tar.bz2; }
