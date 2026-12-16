# -*- coding: utf-8 -*-
"""대문자 바꾸기 0x8008F518 흉내 (2026-12-16): 한글 문자열 전부 안 변함 · 영문 소문자만 대문자"""
import sys, os, glob, struct; R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(R, 'tools'))
from unicorn import *; from unicorn.mips_const import *; import kenc, build_front_ovl as F
sys.stdout.reconfigure(encoding='utf-8'); ovl = F.build()[0]; mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x200000); mu.mem_write(F.OVL_BASE & 0x1FFFFF, ovl); M = kenc.load(); n = bad = 0
def up(b):
    mu.mem_write(0x1E0000, b + b'\0'); mu.reg_write(UC_MIPS_REG_A0, 0x801E0000); mu.reg_write(UC_MIPS_REG_RA, 0x80000F00); mu.emu_start(0x8008F518, 0x80000F00, count=100000); return bytes(mu.mem_read(0x1E0000, len(b) + 1))[:-1]
for f in glob.glob(os.path.join(R, 'data', 'tr', '*.tsv')):
    for l in open(f, encoding='utf-8'):
        if l[0] == '#' or '\t' not in l: continue
        b = kenc.enc(kenc.hud_name(l.rstrip('\n').split('\t')[1]).replace('{CR}', '').replace('{LF}', ''), M); r = up(b); n += 1
        w = bytearray(b); i = 0
        while i < len(w):
            if w[i] >= 0x80: i += 2; continue
            if 97 <= w[i] <= 122: w[i] -= 32
            i += 1
        bad += r != bytes(w)
print('문자열', n, '다름', bad, up(b'Gallonigher'), up(kenc.enc('갈로니거', M)) == kenc.enc('갈로니거', M))
