# -*- coding: utf-8 -*-
"""저장 이름(전각 영문) 흉내 (2026-12-16): 전각 문자열 = 같은 ASCII 문자열과 그리기 목록이 같은지"""
import sys; import build_front_ovl as F, build_game_ovl as G, kenc, os, struct
from unicorn import *; from unicorn.mips_const import *; sys.stdout.reconfigure(encoding='utf-8'); R = F.R; P = lambda a: a & 0x1FFFFF
new = F.build()[0]; orig = open(os.path.join(R, 'work', 'rsc', 'FRONT.OVL'), 'rb').read()
def run(fn, s, *a):
    ram = bytearray(open(os.path.join(R, 'work', 'state', 'u1216h', 'ram.bin'), 'rb').read()); b = P(F.OVL_BASE); ram[b:b + len(new)] = new; ram[0x1E8000:0x1E8000 + len(s) + 1] = s + b'\0'
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x200000); mu.mem_write(0, bytes(ram)); mu.mem_map(0x1F800000, 0x1000); up = []
    def h(uc, x, z, _):
        if x | 0x80000000 == G.LOADIMAGE: up.append(1); uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    mu.hook_add(UC_HOOK_CODE, h)
    for r, v in zip((UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3), (0x801E8000,) + a): mu.reg_write(r, v)
    mu.reg_write(UC_MIPS_REG_SP, 0x801F0000); mu.reg_write(UC_MIPS_REG_RA, 0x80000F00); mu.emu_start(fn, 0x80000F00, count=3000000); m = bytearray(mu.mem_read(0, 0x200000)); m[0x1E7000:0x1F0000] = bytes(0x9000); return bytes(m), mu.reg_read(UC_MIPS_REG_V0), len(up)
t = 'COLONY WARS:hospi 09-Az'; z = ''.join(chr(ord(c) + 0xFEE0) if c != ' ' else '　' for c in t).encode('cp932')
for nm, fn, a in (('폭', 0x80096B04, ()), ('기본', 0x800976E0, (40, 100, 0x808080)), ('M1', 0x80097118, (40, 100, 0x808080)), ('2바이트 함수', 0x80096C3C, (40, 100, 0x808080))):
    A, va, u = run(fn, t.encode(), *a); B, vb, w = run(fn, z, *a); d = [hex(0x80000000 + i) for i in range(0x200000) if A[i] != B[i]]; print(nm, va == vb, '차이', len(d), d[:4], '한글 올림', u, w)
