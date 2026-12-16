# -*- coding: utf-8 -*-
r"""자료실 음성 자막 훅 흉내 (2026-12-16): 자료실 스테이트 램 + 새 FRONT.OVL, 스트림 구조체에 클립·시각을 넣고 SUB 실행
  → 그리기 목록(OT)을 GPU 순서로 따라가며 스테이트 화면 위에 그림. 모든 클립·쪽 검색 검사 포함
  python tools/sim_sub.py → work/sim_sub.png"""
import os, sys, struct
import numpy as np
from PIL import Image
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
from unicorn import *; from unicorn.mips_const import *
import build_front_ovl as F, build_game_ovl as G, build_sub as S, kenc
sys.stdout.reconfigure(encoding='utf-8')
P = lambda a: a & 0x1FFFFF; END = 0x80000F00
new, info, rep = F.build(); orig = open(os.path.join(R, 'work', 'rsc', 'FRONT.OVL'), 'rb').read()
st = os.path.join(R, 'work', 'state', os.environ.get('ST', 'u1216f')); ram = bytearray(open(os.path.join(st, 'ram.bin'), 'rb').read()); n0 = len(orig)
prev = open(os.path.join(R, 'work', 'state', 'prev_front.bin'), 'rb').read() if os.path.exists(os.path.join(R, 'work', 'state', 'prev_front.bin')) else orig
for a in range(0, n0, 4):                                   # 코드·자료: 원본과 같은 워드만 새 것으로(실행 중 바뀐 변수는 살림)
    if ram[P(F.OVL_BASE) + a:P(F.OVL_BASE) + a + 4] in (orig[a:a + 4], prev[a:a + 4]): ram[P(F.OVL_BASE) + a:P(F.OVL_BASE) + a + 4] = new[a:a + 4]
ram[P(F.OVL_BASE) + n0:P(F.OVL_BASE) + len(new)] = new[n0:]   # 꼬리
g = lambda a: struct.unpack_from('<I', ram, P(a))[0]
assert P(F.OVL_BASE) + len(new) < P(0x801bcec0)
tb = {chr(c): struct.unpack_from('<h', ram, 0x4EB70 + 16 * (struct.unpack_from('<i', ram, P(0x8010D168) + 4 * c)[0] + 83) + 14)[0] for c in range(33, 127) if struct.unpack_from('<i', ram, P(0x8010D168) + 4 * c)[0] >= 0}
used = {c for PP in S.clips().values() for _, _, L in PP for x in L for c in x if c.isascii() and c != ' '}
print('부호 폭 다름', {c: (tb.get(c), S.ADV.get(c)) for c in used if tb.get(c) != S.ADV.get(c)})
def machine():
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x200000); mu.mem_write(0, bytes(ram)); mu.mem_map(0x1F800000, 0x1000); log = []
    def hook(uc, a, s, _):
        a |= 0x80000000; r = uc.reg_read
        if a == END: uc.emu_stop(); return
        if a == 0x8006B048:                                  # ClearOTagR(ot, n) — DMA 대신 손으로
            ot, n = P(r(UC_MIPS_REG_A0)), r(UC_MIPS_REG_A1)
            for i in range(n): uc.mem_write(ot + 4 * i, struct.pack('<I', (ot + 4 * i - 4) & 0xFFFFFF if i else 0xFFFFFF))
            uc.reg_write(UC_MIPS_REG_PC, r(UC_MIPS_REG_RA))
        if a == 0x8006B140: uc.reg_write(UC_MIPS_REG_PC, r(UC_MIPS_REG_RA))      # DrawOTag
        if a == G.LOADIMAGE:
            x, y, w, h = struct.unpack('<4h', uc.mem_read(P(r(UC_MIPS_REG_A0)), 8)); log.append((x, y, w, h, bytes(uc.mem_read(P(r(UC_MIPS_REG_A1)), w * h * 2)))); uc.reg_write(UC_MIPS_REG_PC, r(UC_MIPS_REG_RA))
    mu.hook_add(UC_HOOK_CODE, hook); return mu, log
H = g(0x800F708C); CUR = g(0x80041004); OT2 = g(0x801132C0); OT, N = g(0x801132BC), g(0x801132A8) + 1; POOL = g(OT + 0x7CC)
def run(mu, clip, sec, state=2, phase=2, rem=None):      # +0x20 전체 · +0x28 남은 시간(게임은 줄여 감) · phase = [0x80040FE4]
    msf = g(H + 0x10 + 24 * clip) if clip is not None else 0xBF000000
    mu.mem_write(P(CUR), struct.pack('<I', state)); mu.mem_write(P(CUR + 8), struct.pack('<I', msf)); tot = g(H + 0x10 + 24 * clip + 20) if clip is not None else 9000; mu.mem_write(P(CUR + 0x20), struct.pack('<I', tot)); mu.mem_write(P(CUR + 0x28), struct.pack('<i', tot - int(sec * 300) if rem is None else rem)); mu.mem_write(P(0x80040FE4), struct.pack('<I', phase)); mu.mem_write(P(0x801132B8), struct.pack('<I', POOL))
    regs = [UC_MIPS_REG_S0 + i for i in range(8)] + [UC_MIPS_REG_FP, UC_MIPS_REG_GP]
    for i, q in enumerate(regs): mu.reg_write(q, 0x1234000 + i)
    mu.reg_write(UC_MIPS_REG_SP, 0x801FFF00 - 0x400); mu.reg_write(UC_MIPS_REG_RA, END); mu.reg_write(UC_MIPS_REG_A0, OT); mu.reg_write(UC_MIPS_REG_A1, N)
    mu.mem_write(P(0x801132BC), struct.pack('<2I', OT2, OT)); mu.emu_start(0x8009B9EC, END, count=2000000)      # 실제 화면 교체 함수부터(버퍼 맞바꿈 포함)
    assert [mu.reg_read(q) for q in regs] == [0x1234000 + i for i in range(10)], '레지스터 보존 실패'
    m = bytes(mu.mem_read(0, 0x200000)); w = lambda a: struct.unpack_from('<I', m, a)[0]; a = P(OT) + 4 * (N - 1); pr = []
    while a != 0xFFFFFF:
        t = w(a); n = t >> 24
        if n: pr.append([w(a + 4 + 4 * i) for i in range(n)])
        a = t & 0xFFFFFF
        assert len(pr) < 5000
    assert struct.unpack_from('<I', m, P(0x800FB870))[0] == g(0x800FB870); return pr, w(P(0x801132B8)) - POOL
vram = np.frombuffer(open(os.path.join(st, 'vram.bin'), 'rb').read(), '<u2').reshape(512, 1024).copy()
def render(pr, log):
    for x, y, w, h, b in log: vram[y:y + h, x:x + w] = np.frombuffer(b, '<u2').reshape(h, w)
    log.clear(); fb = vram[:480, :640].copy(); c5 = lambda v: np.array([v & 31, v >> 5 & 31, v >> 10 & 31], int); tp = 0
    def bl(b, f): m_ = tp >> 5 & 3; return np.clip((b + f) // 2 if m_ == 0 else b + f if m_ == 1 else b - f if m_ == 2 else b + f // 4, 0, 31)
    for q in pr:
        i = 0
        while i < len(q):
            op = q[i] >> 24
            if op == 0xE1: tp = q[i] & 0x1FF; i += 1
            elif op in (0x60, 0x62):
                x, y, w, h = q[i + 1] & 0xFFFF, q[i + 1] >> 16, q[i + 2] & 0xFFFF, q[i + 2] >> 16
                for Y in range(y, y + h):
                    for X in range(x, x + w): v = bl(c5(int(fb[Y, X])), np.zeros(3, int)); fb[Y, X] = v[0] | v[1] << 5 | v[2] << 10
                i += 3
            elif op in (0x64, 0x66):
                x, y = q[i + 1] & 0xFFFF, q[i + 1] >> 16; u, v_, cl = q[i + 2] & 255, q[i + 2] >> 8 & 255, q[i + 2] >> 16; w, h = q[i + 3] & 0xFFFF, q[i + 3] >> 16
                for r in range(h):
                    for k in range(w):
                        t = int(vram[(tp >> 4 & 1) * 256 + v_ + r, (tp & 15) * 64 + (u + k) // 4]) >> 4 * ((u + k) & 3) & 15; c = int(vram[cl >> 6, (cl & 63) * 16 + t])
                        if c and 0 <= x + k < 640 and y + r < 480: f = c5(c); f = bl(c5(int(fb[y + r, x + k])), f) if op & 2 and c >> 15 else f; fb[y + r, x + k] = f[0] | f[1] << 5 | f[2] << 10
                i += 4
            else: i += 1
    return np.stack([(fb & 31) << 3, (fb >> 5 & 31) << 3, (fb >> 10 & 31) << 3], -1).astype('u1')
if __name__ == '__main__':
    mu, log = machine(); C = S.clips(); ims = []
    for k, t in ((115, 54.0), (115, 5.0), (3, 50.0), (191, .5)): pr, used_ = run(mu, k, t); ims.append(render(pr, log)); print('클립', k, t, '초 프리미티브', len(pr), '풀', used_, 'B')
    Image.fromarray(np.concatenate([np.concatenate(ims[:2], 1), np.concatenate(ims[2:], 1)], 0)).save(os.path.join(R, 'work', 'sim_sub.png'))
    bad = 0; mx = 0; n = 0
    for k, PP in C.items():                                  # 쪽마다 가운데 시각에 그 글자 수만큼 나오는지
        for a, b, L in PP:
            pr, u = run(mu, k, (a + b) / 2); want = sum(1 for x in L for c in x if c != ' '); got = sum(1 for q in pr if q[0] >> 24 in (0x64, 0x66)); n += 1; mx = max(mx, u)
            if got != want: bad += 1; print('다름', k, a, want, got) if bad < 6 else None
    print('전체 쪽', n, '어긋남', bad, '풀 최대', mx, 'B')
    for what, a in (('자막 없는 클립 330', (330, 5, 2)), ('모르는 MSF', (None, 5, 2)), ('멈춤 상태', (3, 50, 0)), ('시작 전', (3, 0.01, 2))): print(what, '→', len(run(mu, *a)[0]), '개')
    for what, kw in (('찾는 중(단계 5, 남은 5)', dict(phase=5, rem=5)), ('단계 1', dict(phase=1, rem=0)), ('켜지는 중(단계 6)', dict(phase=6))): print(what, '→', len(run(mu, 115, 2, **kw)[0]), '개')
    def shown(k, t):                                         # 화면에 나온 쪽 번호: 쪽 글자 수·첫 줄 x 로 가림
        pr, _ = run(mu, k, t); G_ = [q for q in pr if q[0] >> 24 in (0x64, 0x66)]
        return (len(G_), min(q[1] & 0xFFFF for q in G_)) if G_ else None
    bad = 0
    for k, PP in C.items():                                  # ★남은 시간을 줄여 가며 1초마다 — 쪽이 앞에서 뒤로 나오는지
        sig = [shown(k, (a + b) / 2) for a, b, _ in PP]; pos = -1; tot = g(H + 0x10 + 24 * k + 20) / 300; seen = set()
        for i in range(1, int(tot)):
            s_ = shown(k, i)
            if s_ is None: continue
            want = next((j for j, (a, b, _) in enumerate(PP) if int(a / S.TICK) <= int(i * 300) // 16 < int(b / S.TICK)), None)
            if want is None or sig[want] != s_: bad += 1; print('순서 다름', k, i, want) if bad < 6 else None
    print('순서 검사 클립', len(C), '어긋남', bad)
