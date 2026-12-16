# -*- coding: utf-8 -*-
r"""자료실 내레이션 받아쓰기 (2026-12-16) — work/voice/db/db_iii.wav(tools/db_dump.py) → work/voice/db_asr.json
  demucs htdemucs 목소리 분리 → faster-whisper large-v3(구간 시각 포함) · 고유명사 프롬프트(행성·세력·함선) · 이어하기 됨
  (뉴클리어 스트라이크 tools/voice_asr2.py 방식)
  C:/claude/utils/whisper-venv/Scripts/python.exe tools/db_asr.py"""
import os, sys, glob, json, wave
import numpy as np, torch
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from demucs.pretrained import get_model
from demucs.apply import apply_model
from faster_whisper import WhisperModel
PROMPT = ('Colony Wars system database. League of Free Worlds, Earth Navy, Earth Empire, Sol, Alpha-Centauri, Draco, Diomedes, '
          'Gallonigher, Bennay, Evanstar, Midas, Fortuna, Acheron, Galatea, Morpheus, Proteus, Helios, Titan, Dreadnought, '
          'S-5 Vampire, S-4 Dark Angel, T-9 Tornado, warp hole, jump gate, starport.')
OUT = os.path.join(ROOT, 'work', 'voice', 'db_asr.json')


def main():
    res = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    dm = get_model('htdemucs'); dm.eval()
    wm = WhisperModel('large-v3', device='cuda', compute_type='float16')
    for p in sorted(glob.glob(os.path.join(ROOT, 'work', 'voice', 'db', 'db_*.wav'))):
        k = os.path.basename(p)[:-4]
        if k in res: continue
        w = wave.open(p); sr = w.getframerate(); pcm = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
        if w.getnchannels() == 2: pcm = pcm.reshape(-1, 2).mean(1)
        a = np.interp(np.arange(0, len(pcm), sr / 44100), np.arange(len(pcm)), pcm).astype(np.float32)
        with torch.no_grad():
            src = apply_model(dm, torch.from_numpy(np.stack([a, a]))[None], device=dev, split=True, overlap=0.25)[0]
        v = src[dm.sources.index('vocals')].mean(0).cpu().numpy()
        v16 = v[np.round(np.arange(0, len(v), 44100 / 16000)).astype(int).clip(0, len(v) - 1)].astype(np.float32)
        vr, rr = float(np.sqrt((v ** 2).mean())), float(np.sqrt((a ** 2).mean()))
        pk = float(np.abs(v16).max()) or 1.0
        seg, _ = wm.transcribe((v16 / pk * 0.9).astype(np.float32), language='en', beam_size=5, condition_on_previous_text=False,
                               initial_prompt=PROMPT, vad_filter=True)
        S = [[round(s.start, 2), round(s.end, 2), s.text.strip(), round(s.avg_logprob, 2), round(s.no_speech_prob, 2)] for s in seg if s.text.strip()]
        res[k] = {'dur': round(len(pcm) / sr, 2), 'vrms': round(vr, 4), 'rms': round(rr, 4), 'seg': S}
        json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        print(k, '%.1fs' % (len(pcm) / sr), ' '.join(s[2] for s in S)[:100], flush=True)
    print('끝', len(res))


if __name__ == '__main__':
    main()
