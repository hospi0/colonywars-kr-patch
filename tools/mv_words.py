# -*- coding: utf-8 -*-
r"""동영상 낱말 시각 받아쓰기 (2026-12-16, 하스피 «이제 동영상 한글화작업하자») — mv_asr.py 를 낱말 시각으로
  demucs 목소리 → faster-whisper large-v3 word_timestamps → work/movie/mv_words.json {이름: [[시작, 끝, 낱말], …]}
  자막 줄 나누기(문장·쉼표 단위)에 씀. 이어하기."""
import os, sys, glob, json, wave
import numpy as np, torch
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from demucs.pretrained import get_model
from demucs.apply import apply_model
from faster_whisper import WhisperModel
PROMPT = ('Colony Wars. League of Free Worlds, Earth Navy, Earth Empire, Sol, Alpha-Centauri, Draco, Diomedes, Gallonigher, '
          'Bennay, Evanstar, Midas, Fortuna, Helios, Titan, Dreadnought, warp hole, jump gate, starport, Mother.')
OUT = os.path.join(ROOT, 'work', 'movie', 'mv_words.json')
def segs_old(wm, x):
    pk = float(np.abs(x).max()) or 1.0
    S, _ = wm.transcribe((x / pk * 0.9).astype(np.float32), language='en', beam_size=5, condition_on_previous_text=False, initial_prompt=PROMPT, vad_filter=True)
    return [[round(s.start, 2), round(s.end, 2), s.text.strip(), round(s.avg_logprob, 2)] for s in S if s.text.strip()]
def main():
    res = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'; dm = get_model('htdemucs'); dm.eval()
    wm = WhisperModel('large-v3', device='cuda', compute_type='float16')
    for p in sorted(glob.glob(os.path.join(ROOT, 'work', 'movie', 'disc*', '*.wav'))):
        k = os.path.basename(os.path.dirname(p)) + '/' + os.path.basename(p)[:-4]
        if k in res or k == 'disc1/LOGO': continue
        w = wave.open(p); sr = w.getframerate(); ch = w.getnchannels()
        st = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32).reshape(-1, ch) / 32768
        a = np.stack([np.interp(np.arange(0, len(st), sr / 44100), np.arange(len(st)), st[:, c]) for c in range(ch)]).astype(np.float32)
        if ch == 1: a = np.concatenate([a, a])
        with torch.no_grad(): src = apply_model(dm, torch.from_numpy(a)[None], device=dev, split=True, overlap=0.25)[0]
        v = src[dm.sources.index('vocals')].mean(0).cpu().numpy(); m = a.mean(0)
        r16 = lambda x: x[np.round(np.arange(0, len(x), 44100 / 16000)).astype(int).clip(0, len(x) - 1)].astype(np.float32)
        x = r16(v); pk = float(np.abs(x).max()) or 1.0
        S, _ = wm.transcribe((x / pk * 0.9).astype(np.float32), language='en', beam_size=5, condition_on_previous_text=False, initial_prompt=PROMPT, vad_filter=True, word_timestamps=True)
        res[k] = [[round(w.start, 2), round(w.end, 2), w.word] for s_ in S for w in (s_.words or [])]
        json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        print(k, len(res[k]), ''.join(w[2] for w in res[k])[:100], flush=True)
    print('끝', len(res))
if __name__ == '__main__': main()
