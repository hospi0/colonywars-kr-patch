# -*- coding: utf-8 -*-
r"""FRONT.OVL 훅 흉내 (2026-12-16) — 자료실 스테이트(work/state/database) 램에 원래/패치 FRONT.OVL 을 올려
  같은 영어 문자열이면 렌더러 결과 램이 같아야 하고(오버레이·꼬리·스택 제외), 한글은 LoadImage·그림으로 확인
  python tools/sim_front.py → work/sim_front.png"""
import os, sys, struct
import numpy as np
from PIL import Image
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
from unicorn import *; from unicorn.mips_const import *
import build_front_ovl as F, build_game_ovl as G, kenc
sys.stdout.reconfigure(encoding='utf-8')
P = lambda a: a & 0x1FFFFF; END = 0x80000F00
new, info, rep = F.build(); orig = open(os.path.join(R, 'work', 'rsc', 'FRONT.OVL'), 'rb').read()
ram0 = bytearray(open(os.path.join(R, 'work', 'state', 'database', 'ram.bin'), 'rb').read())
assert ram0[P(F.OVL_BASE):P(F.OVL_BASE) + 0x1000] == orig[:0x1000], '스테이트에 올라간 FRONT.OVL 이 다름'
log = []
def machine(ovl):
    ram = bytearray(ram0); ram[P(F.OVL_BASE):P(F.OVL_BASE) + len(ovl)] = ovl
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x200000); mu.mem_write(0, bytes(ram)); mu.mem_map(0x1F800000, 0x1000)
    def hook(uc, a, s, _):
        a |= 0x80000000; r = uc.reg_read
        if a == END: uc.emu_stop(); return
        if a == G.LOADIMAGE:
            x, y, w, h = struct.unpack('<4h', uc.mem_read(P(r(UC_MIPS_REG_A0)), 8)); log.append(('load', x, y, w, h, bytes(uc.mem_read(P(r(UC_MIPS_REG_A1)), w * h * 2))))
            uc.reg_write(UC_MIPS_REG_PC, r(UC_MIPS_REG_RA))
    mu.hook_add(UC_HOOK_CODE, hook)
    return mu
STR = 0x801F8000
def run(mu, fn, s, args):
    mu.mem_write(P(STR), s + b'\0'); sp = 0x801F0000
    mu.mem_write(P(sp + 0x10), struct.pack('<4I', *args[4:8]))
    mu.reg_write(UC_MIPS_REG_SP, sp); mu.reg_write(UC_MIPS_REG_RA, END)
    for r_, v in zip((UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3), args[:4]): mu.reg_write(r_, (STR if v == 'S' else v) & 0xFFFFFFFF)
    mu.emu_start(fn, END, count=3000000)
    return np.frombuffer(bytes(mu.mem_read(0, 0x200000)), 'u1').copy(), mu.reg_read(UC_MIPS_REG_V0)
lo_ex = [(P(F.OVL_BASE), P(F.OVL_BASE) + len(new)), (0x1E0000, 0x200000)]
def cmp(a, b):
    d = np.nonzero(a != b)[0]
    return [i for i in d if not any(x <= i < y for x, y in lo_ex)]
TESTS = [('M3 기본', 0x800976E0, ['S', 40, 100, 0x808080, 0, 0, 0, 0]), ('M1', 0x80097118, ['S', 40, 100, 0x808080, 0, 0, 0, 0]),
         ('M2', 0x80097440, ['S', 40, 100, 0x808080, 0, 0, 0, 0]), ('M4', 0x800979CC, ['S', 40, 200, 0x808080, 0, 0, 0, 0]),
         ('M5', 0x80097CD4, ['S', 40, 200, 0x808080, 0, 0, 0, 0]), ('MD', 0x800B65E8, ['S', 40, 100, 0x808080, 0, 0, 0, 0]),
         ('W1 폭', 0x80096B04, ['S', 0, 0, 0, 0, 0, 0, 0]), ('W2 폭[]', 0x80099370, ['S', 0, 0, 0, 0, 0, 0, 0])]
s_en = b'Mission Briefing: Alpha 7'
for name, fn, args in TESTS:
    try:
        A, va = run(machine(orig), fn, s_en, args); B, vb = run(machine(new), fn, s_en, args); d = cmp(A, B)
        print(f'{name:8} {hex(fn)} 영어 v0 {va}/{vb} 램 차이 {len(d)}', [hex(0x80000000 + i) for i in d[:5]])
    except UcError as e: print(name, '흉내 오류', e)
s_ko = kenc.enc('임무 브리핑: 알파 7 편대')
for name, fn, args in TESTS:
    log.clear()
    try:
        B, vb = run(machine(new), fn, s_ko, args); print(f'{name:8} 한글 v0 {vb} LoadImage {len(log)}', [l[1:5] for l in log[:2]])
    except UcError as e: print(name, '한글 흉내 오류', e)

# --- 그림: M3 로 영어·한글 한 줄씩 그린 뒤 바뀐 램에서 SPRT(+E1)·POLY_FT4 를 찾아 VRAM(업로드 반영) 위에 그림
vram = np.frombuffer(open(os.path.join(R, 'work', 'state', 'database', 'vram.bin'), 'rb').read(), '<u2').reshape(512, 1024).copy()
canvas = np.zeros((90, 320, 3), 'u1'); canvas[:] = (20, 30, 60)
def tex(tp, clut, u, v):
    px = (tp & 15) * 64; py = (tp >> 4 & 1) * 256; mode = tp >> 7 & 3; cx = (clut & 63) * 16; cy = clut >> 6
    if mode == 0:
        t = vram[py + v, px + u // 4]; n = (t >> (4 * (u & 3))) & 15; return vram[cy, cx + n]
    if mode == 1:
        t = vram[py + v, px + u // 2]; n = (t >> (8 * (u & 1))) & 255; return vram[cy, cx + n]
    return vram[py + v, px + u]
def plot(X, Y, col):
    if col and 0 <= X < 320 and 0 <= Y < 90: canvas[Y, X] = ((col & 31) << 3, (col >> 5 & 31) << 3, (col >> 10 & 31) << 3)
for k, s in enumerate((s_en, s_ko, kenc.enc('기지로 귀환하라. 적 함대 접근 중!'))):
    log.clear(); mu = machine(new); A0 = np.frombuffer(bytes(mu.mem_read(0, 0x200000)), '<u4').copy()
    B, _ = run(mu, 0x800976E0, s, ['S', 20, 20 + k * 22, 0x808080, 0, 0, 0, 0]); Bw = np.frombuffer(B.tobytes(), '<u4')
    for l in log:
        _, x, y, w, h, px = l; vram[y:y + h, x:x + w] = np.frombuffer(px, '<u2').reshape(h, w)
    ch = np.nonzero(A0 != Bw)[0]; cand = sorted(set(j for i in ch for j in range(i - 9, i + 9) if 0 <= j < len(Bw)))
    tp = None; nS = nP = 0; done = set()
    for i in cand:
        if i in done: continue
        w = int(Bw[i]); code = w >> 24
        if code == 0xE1: tp = w & 0x1FF
        if code in (0x64, 0x65, 0x66, 0x67):
            xy, uvc, wh = (int(Bw[i + 1]), int(Bw[i + 2]), int(Bw[i + 3])); ww, hh = wh & 0xFFFF, wh >> 16
            if not (0 < ww <= 32 and 0 < hh <= 32): continue
            x0, y0 = xy & 0xFFFF, xy >> 16; u0, v0 = uvc & 255, uvc >> 8 & 255; clut = uvc >> 16
            tp = next((int(Bw[j]) & 0x1FF for j in range(i + 4, i + 60) if int(Bw[j]) >> 24 == 0xE1), None)      # OT 는 역순 연결 → 이 글자에 걸리는 E1 은 «뒤에» 만든 것
            if tp is None: continue
            for r_ in range(hh):
                for c in range(ww): plot(x0 + c, y0 - 20 + r_ if False else (y0 % 90) + r_ - 0, tex(tp, clut, u0 + c, v0 + r_))
            nS += 1; done.update(range(i, i + 4))
        if code in (0x2C, 0x2D, 0x2E, 0x2F):
            v = [int(Bw[i + j]) for j in range(9)]
            xs = [v[1] & 0xFFFF, v[3] & 0xFFFF, v[5] & 0xFFFF, v[7] & 0xFFFF]; ys = [v[1] >> 16, v[3] >> 16, v[5] >> 16, v[7] >> 16]
            us = [v[2] & 255, v[4] & 255, v[6] & 255, v[8] & 255]; vs = [v[2] >> 8 & 255, v[4] >> 8 & 255, v[6] >> 8 & 255, v[8] >> 8 & 255]
            clut = v[2] >> 16; tpg = v[4] >> 16
            ww = max(xs) - min(xs); hh = max(ys) - min(ys)
            if not (0 < ww <= 40 and 0 < hh <= 40): continue
            for r_ in range(hh):
                for c in range(ww): plot(min(xs) + c, min(ys) + r_, tex(tpg, clut, min(us) + c * (max(us) - min(us)) // ww, min(vs) + r_ * (max(vs) - min(vs)) // hh))
            nP += 1; done.update(range(i, i + 9))
    print('그림', k, 'SPRT', nS, 'POLY_FT4', nP)
Image.fromarray(canvas).resize((960, 270), Image.NEAREST).save(os.path.join(R, 'work', 'sim_front.png'))
