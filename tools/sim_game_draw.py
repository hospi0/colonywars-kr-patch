# -*- coding: utf-8 -*-
r"""꼬리 사본 렌더러로 한글 문자열을 돌려 나온 SPRT·DR_MODE 를 VRAM(재배치·업로드 반영) 위에 그려 PNG (2026-12-16)
  python tools/sim_game_draw.py → work/sim_draw.png"""
import os, sys, struct
import numpy as np
from PIL import Image
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
from unicorn.mips_const import *
import sim_game as S, build_game_ovl as B, kenc
sys.stdout.reconfigure(encoding='utf-8')
mu, call, log, info = S.machine(); P = S.P
vram = np.frombuffer(open(os.path.join(R, 'work', 'state', 'usa1', 'vram.bin'), 'rb').read(), '<u2').reshape(512, 1024).copy()
def apply_log():
    for l in log:
        if l[0] == 'move':
            _, x, y, w, h, dx, dy = l; vram[dy:dy + h, dx:dx + w] = vram[y:y + h, x:x + w].copy()
        elif l[0] == 'load':
            _, x, y, w, h, px = l; vram[y:y + h, x:x + w] = np.frombuffer(px, '<u2').reshape(h, w)
    log.clear()
copyA = int(info['copy'][hex(0x8002e5d8)], 16); cp = lambda a: copyA + a - 0x8002E5D8
tr1c = None
STR = 0x801E0000; ST = 0x801E1000
canvas = np.zeros((220, 320, 3), 'u1'); canvas[:] = (20, 30, 60)
def draw_prims(before, after, ydst):
    a = np.frombuffer(before, '<u4'); b = np.frombuffer(after, '<u4'); ch = np.nonzero(a != b)[0]
    tp = None; n = 0
    cand = sorted(set(j for i in ch for j in range(i - 4, i + 5)))
    for i in cand:
        if int(b[i]) >> 24 == 0xE1: tp = int(b[i]) & 0xFFFFFF
    seen = set()
    for i in cand:
        w = int(b[i]); code = w >> 24
        if i in seen: continue
        if code in (0x64, 0x65, 0x66, 0x67) and i + 3 < len(b):
            xy, uvc, wh = int(b[i + 1]), int(b[i + 2]), int(b[i + 3])
            x = (xy & 0xFFFF) - 0; y = xy >> 16; u = uvc & 0xFF; v = uvc >> 8 & 0xFF; clut = uvc >> 16; ww = wh & 0xFFFF; hh = wh >> 16
            if not (0 < ww <= 32 and 0 < hh <= 32): continue
            if tp is None: continue
            seen.update(range(i, i + 4))
            px = (tp & 15) * 64; py = (tp >> 4 & 1) * 256; cx = (clut & 63) * 16; cy = clut >> 6
            pal = vram[cy, cx:cx + 16]
            for r in range(hh):
                for c in range(ww):
                    t = vram[py + v + r, px + (u + c) // 4]; n4 = (t >> (4 * ((u + c) & 3))) & 15; col = pal[n4]
                    if col == 0: continue
                    X = x - 20 + c if kind == '3' else x - X0 + c; Y = ydst + r
                    if 0 <= X < 320 and 0 <= Y < 220: canvas[Y, X] = [min(255, int(q) + v_) if code & 2 and col >> 15 else v_ for q, v_ in zip(canvas[Y, X], ((col & 31) << 3, (col >> 5 & 31) << 3, (col >> 10 & 31) << 3))]
            n += 1
    return n, tp
ORIG = '--orig' in sys.argv
if ORIG:
    cp = lambda a: a
    lines0 = 2
else:
    call(int(info['C']['R'], 16)); apply_log()
lines = [('1c', 0x54, 'Alpha Bravo Mission'), ('3', 0x54, 'Enemy fighters ahead'), ('3', 0x54, '여기는 미다스 우주항.공격받고 있다.'), ('1c', 0x54, '임무 완료 - 기지로 귀환하라!'), ('1c', 0, '함대 사령부 통신'), ('1c', 242, kenc.hud_name('화물_수송선_314  공격받는 중')), ('1c', 242, kenc.hud_name('T-45_썬더차일드  실드 소실'))]
for k, (kind, fb, text) in enumerate(lines[:2] if ORIG else lines):
    mu.mem_write(P(B.FONTBASE), struct.pack('<i', fb)); mu.mem_write(P(STR), kenc.enc(text) + b'\0')
    before = bytes(mu.mem_read(0, 0x200000))
    if kind == '3':
        mu.mem_write(P(ST), struct.pack('<6i', 40, 100, 0, 0, 0, 200)); call(cp(0x8002EA2C), a0=STR, a1=ST)
    else:
        call(cp(0x8002EDF4), a0=STR, a1=160, a2=100)
    after = bytes(mu.mem_read(0, 0x200000)); apply_log()
    X0 = 60
    n, tp = draw_prims(before, after, 10 + k * 30); print(kind, fb, text, '→ SPRT', n, 'tpage', hex(tp) if tp else None)
Image.fromarray(canvas).resize((320 * 3, 220 * 3), Image.NEAREST).save(os.path.join(R, 'work', 'sim_draw_orig.png' if ORIG else 'sim_draw.png'))
